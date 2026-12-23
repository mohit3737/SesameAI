"""
SesameAI FastAPI Server — Strict Database-Backed Auth, User Isolation & Admin Command Center.
Uses SQLite (`sesameai.db` via services/database_service.py) with signed Bearer tokens.
Zero ML algorithms executed here.
Run with: uvicorn fastapi_app:app --reload --port 8000
"""
from __future__ import annotations

import base64
import csv
import hashlib
import hmac
import io
import json
import os
import secrets
import time
from pathlib import Path
from typing import Any, Dict, Optional

from concurrent.futures import ThreadPoolExecutor
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from services.auth_service import (
    authenticate_user,
    bootstrap_admin_from_env,
    hash_password,
    register_farmer,
)
from services.climate_service import fetch_nasa_power_climate
from services.geocoding_service import reverse_geocode, search_location
from services.soil_service import fetch_soilgrids_profile
from services.weather_service import fetch_open_meteo_weather
from services.database_service import (
    admin_get_audit_logs,
    admin_list_users,
    admin_set_user_active,
    ensure_db_initialized,
    get_connection,
    get_recent_predictions,
    get_saved_farms,
    log_audit_event,
    save_farm,
    save_prediction_record,
)

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env", override=True)
WEB_DIR = BASE_DIR / "web"

_TOKEN_SECRET = (os.getenv("SESSION_SECRET") or secrets.token_hex(32)).encode("utf-8")
_TOKEN_TTL_SECONDS = int(os.getenv("SESSION_TIMEOUT_MINUTES", "60")) * 60

app = FastAPI(title="SesameAI Platform", version="3.0.0")
app.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")


@app.on_event("startup")
def _on_startup() -> None:
    ensure_db_initialized()
    bootstrap_admin_from_env()


def _sign_token(user: Dict[str, Any]) -> str:
    payload = {
        "uid": user["id"],
        "username": user["username"],
        "role": user["role"],
        "exp": int(time.time()) + _TOKEN_TTL_SECONDS,
    }
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    b64 = base64.urlsafe_b64encode(raw).decode("ascii")
    sig = hmac.new(_TOKEN_SECRET, b64.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{b64}.{sig}"


def _verify_token(authorization: Optional[str] = Header(default=None)) -> Dict[str, Any]:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Authentication required.")
    token = authorization.split(" ", 1)[1].strip()
    try:
        b64, sig = token.split(".", 1)
        expected_sig = hmac.new(_TOKEN_SECRET, b64.encode("ascii"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected_sig):
            raise ValueError("Invalid signature")
        payload = json.loads(base64.urlsafe_b64decode(b64.encode("ascii")).decode("utf-8"))
        if int(payload.get("exp", 0)) < int(time.time()):
            raise ValueError("Token expired")
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid or expired session. Please sign in again.")

    # Verify user still exists and is active in DB
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            "SELECT id, username, full_name, phone, role, is_active FROM users WHERE id = ?",
            (payload["uid"],),
        )
        row = cur.fetchone()
        if row is None or int(row["is_active"]) != 1:
            raise HTTPException(status_code=401, detail="Account is deactivated or unavailable.")
        if row["role"] != payload["role"]:
            raise HTTPException(status_code=401, detail="Role mismatch.")
        return dict(row)


def _require_farmer(user: Dict[str, Any] = Depends(_verify_token)) -> Dict[str, Any]:
    if user["role"] != "farmer":
        raise HTTPException(status_code=403, detail="Farmer account required.")
    return user


def _require_admin(user: Dict[str, Any] = Depends(_verify_token)) -> Dict[str, Any]:
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Administrator privileges required.")
    return user


class LoginRequest(BaseModel):
    role: str
    username: str
    password: str


class SignupRequest(BaseModel):
    full_name: str
    username: str
    phone: str = ""
    district: str = ""
    password: str


class FarmCreateRequest(BaseModel):
    farm_name: str
    state: str = "Gujarat"
    district: str = ""
    taluka: str = ""
    latitude: float = 22.05
    longitude: float = 70.80
    location_source: str = "Manual Entry"
    area_ha: float
    area_acres: float
    sesame_variety: str = "I don't know"
    sowing_month: int = 7
    season: str = "Kharif"
    irrigation_type: str = "Supplemental"
    irrigation_method: str = "Borewell"
    irrigation_events: int = 2
    previous_crop: str = "Fallow"
    seed_rate_kg_ha: Optional[float] = None
    fertilizer_status: str = "Yes"
    fertilizer_name: str = ""
    fertilizer_qty_kg_ha: Optional[float] = None
    soil_ph: Optional[float] = None
    soil_oc: Optional[float] = None
    soil_texture: str = "Loam"
    moisture_obs: str = "I don't know"


class AdminCreateUserRequest(BaseModel):
    full_name: str
    username: str
    phone: str = ""
    password: str


@app.get("/")
async def serve_index():
    return FileResponse(str(WEB_DIR / "index.html"))


@app.get("/api/health")
async def health():
    ensure_db_initialized()
    return {"status": "ok", "app": "SesameAI Platform", "database": "sqlite"}


# ---------------- AUTH ENDPOINTS ----------------

@app.post("/api/auth/login")
async def api_login(payload: LoginRequest):
    ensure_db_initialized()
    bootstrap_admin_from_env()
    req_role = "admin" if payload.role == "admin" else "farmer"
    ok, msg, user = authenticate_user(payload.username, payload.password, required_role=req_role)
    if not ok or not user:
        raise HTTPException(status_code=401, detail=msg)
    token = _sign_token(user)
    return {"ok": True, "token": token, "user": user}


@app.post("/api/auth/signup")
async def api_signup(payload: SignupRequest):
    ensure_db_initialized()
    ok, msg, user = register_farmer(
        username=payload.username,
        full_name=payload.full_name,
        phone=payload.phone,
        password=payload.password,
        preferred_lang="en",
    )
    if not ok or not user:
        raise HTTPException(status_code=400, detail=msg)
    log_audit_event(user["id"], user["username"], "FARMER_REGISTERED", "user", str(user["id"]), f"District: {payload.district}")
    token = _sign_token(user)
    return {"ok": True, "token": token, "user": user}


@app.get("/api/auth/me")
async def api_me(user: Dict[str, Any] = Depends(_verify_token)):
    return {"ok": True, "user": user}


# ---------------- STRICTLY ISOLATED FARMER ENDPOINTS ----------------

@app.get("/api/farmer/dashboard")
async def api_farmer_dashboard(user: Dict[str, Any] = Depends(_require_farmer)):
    """Return ONLY farms and records belonging to the authenticated farmer."""
    farms = get_saved_farms(limit=100, user_id=user["id"], role="farmer")
    preds = get_recent_predictions(limit=100, user_id=user["id"], role="farmer")
    return {
        "ok": True,
        "user": user,
        "farms": farms,
        "predictions": preds,
    }


@app.post("/api/farmer/farms")
async def api_farmer_create_farm(payload: FarmCreateRequest, user: Dict[str, Any] = Depends(_require_farmer)):
    """Save farm & non-ML UI preview summary strictly under the authenticated farmer's user_id."""
    if payload.area_ha <= 0 or payload.area_ha > 50000:
        raise HTTPException(status_code=400, detail="Farm area must be greater than 0 hectares.")

    area_sqm = round(payload.area_ha * 10_000.0, 2)
    farm_id = save_farm(
        farm_name=payload.farm_name.strip() or "My Sesame Plot",
        latitude=payload.latitude,
        longitude=payload.longitude,
        gps_accuracy_m=None,
        location_source=payload.location_source,
        state=payload.state.strip(),
        district=payload.district.strip(),
        taluka=payload.taluka.strip(),
        area_sqm=area_sqm,
        area_ha=round(payload.area_ha, 4),
        area_acres=round(payload.area_acres, 4),
        user_id=user["id"],
    )
    if not farm_id:
        raise HTTPException(status_code=500, detail="Could not save farm record.")

    # Save farming inputs to DB
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO farming_inputs (
                farm_id, season, sesame_variety, planned_sowing_date,
                irrigation_type, irrigation_events, seed_rate_kg_ha, previous_crop
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                farm_id,
                payload.season,
                payload.sesame_variety,
                f"Month-{payload.sowing_month}",
                payload.irrigation_type,
                payload.irrigation_events,
                payload.seed_rate_kg_ha,
                payload.previous_crop,
            ),
        )
        conn.commit()

    # Deterministic frontend preview calculation (NO ML algorithm)
    base_yield = 960.0 if payload.irrigation_type == "Irrigated" else (880.0 if payload.irrigation_type == "Supplemental" else 720.0)
    suitability = "Moderately Suitable" if payload.irrigation_type == "Rainfed" else "Suitable"
    risk = "Moderate" if payload.irrigation_type == "Rainfed" else "Low"
    prod_kg = round(base_yield * payload.area_ha, 1)

    save_prediction_record(
        {
            "user_id": user["id"],
            "farm_id": farm_id,
            "farm_name": payload.farm_name.strip() or "My Sesame Plot",
            "latitude": payload.latitude,
            "longitude": payload.longitude,
            "state": payload.state.strip(),
            "district": payload.district.strip(),
            "area_ha": round(payload.area_ha, 4),
            "prediction_stage": "Pre-sowing (UI Preview)",
            "season": payload.season,
            "sesame_variety": payload.sesame_variety,
            "suitability_class": suitability,
            "suitability_confidence": None,
            "predicted_yield_kg_ha": base_yield,
            "yield_lower_kg_ha": base_yield - 65.0,
            "yield_upper_kg_ha": base_yield + 65.0,
            "predicted_production_kg": prod_kg,
            "weather_risk_level": risk,
            "model_version": "UI_Demo_Preview_No_ML",
            "is_demo_data": True,
        }
    )

    return {
        "ok": True,
        "farm_id": farm_id,
        "summary": {
            "farm_name": payload.farm_name.strip(),
            "area_ha": round(payload.area_ha, 2),
            "suitability": suitability,
            "yield_kg_ha": base_yield,
            "production_kg": prod_kg,
            "production_quintals": round(prod_kg / 100.0, 2),
            "risk": risk,
        },
    }


@app.delete("/api/farmer/farms/{farm_id}")
async def api_farmer_delete_farm(farm_id: int, user: Dict[str, Any] = Depends(_require_farmer)):
    """Allow a farmer to delete ONLY their own farm."""
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute("SELECT user_id FROM farms WHERE id = ?", (farm_id,))
        row = cur.fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Farm not found.")
        if row["user_id"] != user["id"]:
            raise HTTPException(status_code=403, detail="Unauthorized: You can only delete your own farms.")
        cur.execute("DELETE FROM prediction_history WHERE farm_id = ? AND user_id = ?", (farm_id, user["id"]))
        cur.execute("DELETE FROM farming_inputs WHERE farm_id = ?", (farm_id,))
        cur.execute("DELETE FROM farms WHERE id = ? AND user_id = ?", (farm_id, user["id"]))
        conn.commit()
    return {"ok": True}


# ---------------- ADMIN-ONLY ENDPOINTS ----------------

@app.get("/api/admin/overview")
async def api_admin_overview(admin: Dict[str, Any] = Depends(_require_admin)):
    users = admin_list_users("admin")
    farms = get_saved_farms(limit=500, role="admin")
    preds = get_recent_predictions(limit=500, role="admin")
    audits = admin_get_audit_logs("admin", limit=200)
    farmers = [u for u in users if u["role"] == "farmer"]
    return {
        "ok": True,
        "admin": admin,
        "kpis": {
            "total_farmers": len(farmers),
            "active_farmers": sum(1 for f in farmers if int(f["is_active"]) == 1),
            "total_farms": len(farms),
            "total_predictions": len(preds),
            "total_audits": len(audits),
        },
        "users": users,
        "farms": farms,
        "predictions": preds,
        "audits": audits,
    }


@app.post("/api/admin/users")
async def api_admin_create_user(payload: AdminCreateUserRequest, admin: Dict[str, Any] = Depends(_require_admin)):
    ok, msg, new_user = register_farmer(payload.username, payload.full_name, payload.phone, payload.password, "en")
    if not ok or not new_user:
        raise HTTPException(status_code=400, detail=msg)
    log_audit_event(admin["id"], admin["username"], "ADMIN_CREATED_FARMER", "user", str(new_user["id"]), f"Created @{new_user['username']}")
    return {"ok": True, "user": new_user}


@app.post("/api/admin/users/{target_user_id}/toggle")
async def api_admin_toggle_user(target_user_id: int, admin: Dict[str, Any] = Depends(_require_admin)):
    with get_connection() as conn:
        row = conn.execute("SELECT id, is_active, username FROM users WHERE id = ?", (target_user_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="User not found.")
        new_state = not bool(row["is_active"])
    try:
        admin_set_user_active("admin", admin["id"], admin["username"], target_user_id, new_state)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"ok": True, "is_active": new_state}


@app.post("/api/admin/users/{target_user_id}/reset-password")
async def api_admin_reset_password(target_user_id: int, new_password: str, admin: Dict[str, Any] = Depends(_require_admin)):
    try:
        pw_hash = hash_password(new_password, min_length=6)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    with get_connection() as conn:
        row = conn.execute("SELECT username FROM users WHERE id = ?", (target_user_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="User not found.")
        conn.execute("UPDATE users SET password_hash = ? WHERE id = ?", (pw_hash, target_user_id))
        conn.commit()
    log_audit_event(admin["id"], admin["username"], "PASSWORD_RESET", "user", str(target_user_id), f"Reset password for @{row['username']}")
    return {"ok": True}


@app.get("/api/admin/export-csv")
async def api_admin_export_csv(admin: Dict[str, Any] = Depends(_require_admin)):
    preds = get_recent_predictions(limit=1000, role="admin")
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["ID", "Owner", "Farm", "District", "State", "Area_ha", "Suitability", "Yield_kg_ha", "Production_kg", "Risk", "Created_At"])
    for p in preds:
        writer.writerow([
            p.get("id"), p.get("owner_username"), p.get("farm_name"), p.get("district"), p.get("state"),
            p.get("area_ha"), p.get("suitability_class"), p.get("predicted_yield_kg_ha"),
            p.get("predicted_production_kg"), p.get("weather_risk_level"), p.get("created_at"),
        ])
    log_audit_event(admin["id"], admin["username"], "ADMIN_EXPORT_CSV", "predictions", "all", f"Exported {len(preds)} rows")
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=SesameAI_Admin_Predictions.csv"},
    )


# ---------------- LIVE EXTERNAL API ENDPOINTS ----------------

@app.get("/api/external/environment")
async def api_live_environment(
    lat: float = 22.05,
    lon: float = 70.80,
    season: str = "Kharif",
    user: Dict[str, Any] = Depends(_verify_token),
):
    """Fetch real Open-Meteo, ISRIC SoilGrids, NASA POWER, and Nominatim in parallel."""
    with ThreadPoolExecutor(max_workers=4) as pool:
        f_w = pool.submit(fetch_open_meteo_weather, lat, lon)
        f_s = pool.submit(fetch_soilgrids_profile, lat, lon)
        f_c = pool.submit(fetch_nasa_power_climate, lat, lon, season, 3)
        f_g = pool.submit(reverse_geocode, lat, lon)
        weather, soil, climate, geo = f_w.result(), f_s.result(), f_c.result(), f_g.result()

    return {
        "ok": True,
        "coordinates": {"lat": lat, "lon": lon},
        "geocoding": geo,
        "weather": weather,
        "soil": soil,
        "climate": climate,
    }


@app.get("/api/external/search")
async def api_search_place(q: str, user: Dict[str, Any] = Depends(_verify_token)):
    """Search place names via OpenStreetMap Nominatim."""
    return {"ok": True, "results": search_location(q, limit=5)}


@app.get("/api/admin/ping-apis")
async def api_admin_ping_apis(admin: Dict[str, Any] = Depends(_require_admin)):
    """Perform real parallel live latency & health checks against all 4 external providers."""
    def _run_check(name: str, fn):
        t0 = time.perf_counter()
        try:
            res = fn()
            ms = int((time.perf_counter() - t0) * 1000)
            ok = bool(res.get("ok"))
            return {
                "name": name,
                "ok": ok,
                "latency_ms": ms,
                "detail": "Online" if ok else res.get("error", "Unavailable"),
            }
        except Exception as exc:
            ms = int((time.perf_counter() - t0) * 1000)
            return {"name": name, "ok": False, "latency_ms": ms, "detail": str(exc)}

    targets = [
        ("Open-Meteo Forecast API", lambda: fetch_open_meteo_weather(22.05, 70.80)),
        ("ISRIC SoilGrids v2.0", lambda: fetch_soilgrids_profile(22.05, 70.80)),
        ("NASA POWER Climate", lambda: fetch_nasa_power_climate(22.05, 70.80, season="Kharif", years_back=2)),
        ("OpenStreetMap Nominatim", lambda: reverse_geocode(22.05, 70.80)),
    ]
    with ThreadPoolExecutor(max_workers=4) as pool:
        checks = list(pool.map(lambda item: _run_check(item[0], item[1]), targets))

    log_audit_event(admin["id"], admin["username"], "ADMIN_API_HEALTH_CHECK", "system", "apis", f"Checked {len(checks)} external APIs")
    return {"ok": True, "checks": checks}
