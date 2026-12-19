"""
Database service for SesameAI (PostgreSQL when DATABASE_URL is set, SQLite fallback otherwise).
Enforces ownership and role-based access control at the data-access layer.
"""
from __future__ import annotations

import json
import logging
import sqlite3
from contextlib import contextmanager
from typing import Any, Dict, List, Optional

from config import DATABASE_URL, SQLITE_DB_PATH
from database.init_db import init_sqlite_db

logger = logging.getLogger(__name__)


def _is_postgres() -> bool:
    return bool(DATABASE_URL and DATABASE_URL.startswith(("postgres://", "postgresql://")))


def ensure_db_initialized() -> None:
    """Ensure local SQLite database is initialized (or verify Postgres)."""
    if not _is_postgres():
        init_sqlite_db(SQLITE_DB_PATH)


@contextmanager
def get_connection():
    """Yield a database connection (PostgreSQL if configured, else SQLite)."""
    if _is_postgres():
        try:
            import psycopg2
            conn = psycopg2.connect(DATABASE_URL)
            try:
                yield conn
            finally:
                conn.close()
            return
        except Exception as exc:
            logger.error("PostgreSQL connection failed, falling back to SQLite: %s", exc)

    init_sqlite_db(SQLITE_DB_PATH)
    conn = sqlite3.connect(SQLITE_DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


def update_user_language(user_id: int, preferred_lang: str) -> None:
    """Persist user's preferred language ('gu', 'hi', 'en') in the database."""
    if preferred_lang not in ("gu", "hi", "en"):
        return
    try:
        with get_connection() as conn:
            conn.execute("UPDATE users SET preferred_lang = ? WHERE id = ?", (preferred_lang, user_id))
            conn.commit()
    except Exception as exc:
        logger.error("Failed to update user language: %s", exc)


def log_audit_event(
    actor_user_id: Optional[int],
    actor_username: str,
    action: str,
    target_type: str = "",
    target_id: str = "",
    details: str = "",
) -> None:
    """Record an administrative or security audit event."""
    try:
        with get_connection() as conn:
            conn.execute(
                """
                INSERT INTO audit_logs (actor_user_id, actor_username, action, target_type, target_id, details)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (actor_user_id, actor_username, action, target_type, str(target_id), details),
            )
            conn.commit()
    except Exception as exc:
        logger.error("Failed to write audit log: %s", exc)


def save_farm(
    farm_name: str,
    latitude: float,
    longitude: float,
    gps_accuracy_m: Optional[float],
    location_source: str,
    state: str = "",
    district: str = "",
    taluka: str = "",
    area_sqm: Optional[float] = None,
    area_ha: Optional[float] = None,
    area_acres: Optional[float] = None,
    boundary_geojson: Optional[dict] = None,
    user_id: Optional[int] = None,
) -> Optional[int]:
    """Save a farm owned by user_id and optional boundary polygon. Returns farm_id."""
    try:
        with get_connection() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO farms (
                    user_id, farm_name, latitude, longitude, gps_accuracy_m, location_source,
                    state, district, taluka, area_sqm, area_ha, area_acres
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    farm_name,
                    latitude,
                    longitude,
                    gps_accuracy_m,
                    location_source,
                    state,
                    district,
                    taluka,
                    area_sqm,
                    area_ha,
                    area_acres,
                ),
            )
            farm_id = cur.lastrowid
            if boundary_geojson and farm_id and area_sqm is not None:
                cur.execute(
                    """
                    INSERT INTO farm_boundaries (farm_id, geojson, area_sqm, area_ha, area_acres)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        farm_id,
                        json.dumps(boundary_geojson),
                        area_sqm,
                        area_ha,
                        area_acres,
                    ),
                )
            conn.commit()
            return farm_id
    except Exception as exc:
        logger.error("Failed to save farm: %s", exc)
        return None


def save_prediction_record(record: Dict[str, Any]) -> Optional[int]:
    """Persist a prediction result to prediction_history."""
    try:
        with get_connection() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO prediction_history (
                    user_id, farm_id, farm_name, latitude, longitude, state, district, area_ha,
                    prediction_stage, season, sesame_variety, suitability_class,
                    suitability_confidence, predicted_yield_kg_ha, yield_lower_kg_ha,
                    yield_upper_kg_ha, predicted_production_kg, weather_risk_level,
                    model_version, is_demo_data
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record.get("user_id"),
                    record.get("farm_id"),
                    record.get("farm_name", "Unnamed Farm"),
                    record.get("latitude"),
                    record.get("longitude"),
                    record.get("state", ""),
                    record.get("district", ""),
                    record.get("area_ha"),
                    record.get("prediction_stage", "Pre-sowing"),
                    record.get("season", "Kharif"),
                    record.get("sesame_variety", ""),
                    record.get("suitability_class", ""),
                    record.get("suitability_confidence"),
                    record.get("predicted_yield_kg_ha", 0.0),
                    record.get("yield_lower_kg_ha"),
                    record.get("yield_upper_kg_ha"),
                    record.get("predicted_production_kg", 0.0),
                    record.get("weather_risk_level", "Moderate"),
                    record.get("model_version", "unknown"),
                    1 if record.get("is_demo_data") else 0,
                ),
            )
            conn.commit()
            return cur.lastrowid
    except Exception as exc:
        logger.error("Failed to save prediction record: %s", exc)
        return None


def get_recent_predictions(
    limit: int = 15,
    user_id: Optional[int] = None,
    role: str = "farmer",
) -> List[Dict[str, Any]]:
    """Fetch prediction history scoped by role/ownership."""
    try:
        with get_connection() as conn:
            cur = conn.cursor()
            if role == "admin":
                cur.execute(
                    """
                    SELECT p.id, p.user_id, u.username AS owner_username, p.farm_name,
                           p.latitude, p.longitude, p.state, p.district, p.area_ha,
                           p.prediction_stage, p.season, p.sesame_variety, p.suitability_class,
                           p.suitability_confidence, p.predicted_yield_kg_ha,
                           p.predicted_production_kg, p.weather_risk_level, p.model_version,
                           p.is_demo_data, p.created_at
                    FROM prediction_history p
                    LEFT JOIN users u ON p.user_id = u.id
                    ORDER BY p.id DESC
                    LIMIT ?
                    """,
                    (limit,),
                )
            else:
                if user_id is None:
                    return []
                cur.execute(
                    """
                    SELECT id, user_id, farm_name, latitude, longitude, state, district, area_ha,
                           prediction_stage, season, sesame_variety, suitability_class,
                           suitability_confidence, predicted_yield_kg_ha,
                           predicted_production_kg, weather_risk_level, model_version,
                           is_demo_data, created_at
                    FROM prediction_history
                    WHERE user_id = ?
                    ORDER BY id DESC
                    LIMIT ?
                    """,
                    (user_id, limit),
                )
            return [dict(row) for row in cur.fetchall()]
    except Exception as exc:
        logger.error("Failed to fetch recent predictions: %s", exc)
        return []


def get_saved_farms(
    limit: int = 20,
    user_id: Optional[int] = None,
    role: str = "farmer",
) -> List[Dict[str, Any]]:
    """Fetch saved farms scoped strictly to owner unless role == 'admin'."""
    try:
        with get_connection() as conn:
            cur = conn.cursor()
            if role == "admin":
                cur.execute(
                    """
                    SELECT f.id, f.user_id, u.username AS owner_username, f.farm_name,
                           f.latitude, f.longitude, f.gps_accuracy_m, f.location_source,
                           f.state, f.district, f.taluka, f.area_sqm, f.area_ha, f.area_acres, f.created_at
                    FROM farms f
                    LEFT JOIN users u ON f.user_id = u.id
                    ORDER BY f.id DESC
                    LIMIT ?
                    """,
                    (limit,),
                )
            else:
                if user_id is None:
                    return []
                cur.execute(
                    """
                    SELECT id, user_id, farm_name, latitude, longitude, gps_accuracy_m,
                           location_source, state, district, taluka,
                           area_sqm, area_ha, area_acres, created_at
                    FROM farms
                    WHERE user_id = ?
                    ORDER BY id DESC
                    LIMIT ?
                    """,
                    (user_id, limit),
                )
            return [dict(r) for r in cur.fetchall()]
    except Exception as exc:
        logger.error("Failed to fetch saved farms: %s", exc)
        return []


def get_farm_by_id(farm_id: int, user_id: int, role: str) -> Optional[Dict[str, Any]]:
    """Fetch a single farm only if owned by user_id or caller is admin."""
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM farms WHERE id = ?", (farm_id,))
        row = cur.fetchone()
        if row is None:
            return None
        farm = dict(row)
        if role != "admin" and farm.get("user_id") != user_id:
            raise PermissionError("Unauthorized access to another farmer's farm record.")
        return farm


# --- Admin-Only Data Access Functions ---

def _require_admin(role: str) -> None:
    if role != "admin":
        raise PermissionError("Administrator privileges required.")


def admin_list_users(role: str) -> List[Dict[str, Any]]:
    """List all users without exposing password_hash."""
    _require_admin(role)
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT u.id, u.username, u.full_name, u.phone, u.role, u.is_active,
                   u.preferred_lang, u.created_at, u.last_login_at,
                   (SELECT COUNT(*) FROM farms f WHERE f.user_id = u.id) AS farm_count,
                   (SELECT COUNT(*) FROM prediction_history p WHERE p.user_id = u.id) AS prediction_count
            FROM users u
            ORDER BY u.id DESC
            """
        )
        return [dict(r) for r in cur.fetchall()]


def admin_set_user_active(
    role: str,
    actor_user_id: int,
    actor_username: str,
    target_user_id: int,
    is_active: bool,
) -> bool:
    """Activate or deactivate a user account and record an audit log."""
    _require_admin(role)
    if target_user_id == actor_user_id and not is_active:
        raise ValueError("Administrators cannot deactivate their own active account.")
    with get_connection() as conn:
        conn.execute("UPDATE users SET is_active = ? WHERE id = ?", (1 if is_active else 0, target_user_id))
        conn.commit()
    log_audit_event(
        actor_user_id,
        actor_username,
        "USER_ACTIVATED" if is_active else "USER_DEACTIVATED",
        "user",
        str(target_user_id),
        f"Set is_active={is_active}",
    )
    return True


def admin_get_audit_logs(role: str, limit: int = 100) -> List[Dict[str, Any]]:
    """Fetch audit log entries (admin only)."""
    _require_admin(role)
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT id, actor_user_id, actor_username, action, target_type, target_id, details, created_at
            FROM audit_logs
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        )
        return [dict(r) for r in cur.fetchall()]
