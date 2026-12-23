"""
Strict Authentication, User Data Isolation & Admin RBAC Tests for FastAPI (`fastapi_app.py`).
"""
from __future__ import annotations

from fastapi.testclient import TestClient
import pytest

import config
from database.init_db import init_sqlite_db
from fastapi_app import app


@pytest.fixture()
def api_client(tmp_path, monkeypatch):
    db_file = tmp_path / "test_fastapi.db"
    monkeypatch.setattr(config, "SQLITE_DB_PATH", str(db_file))
    import services.database_service as db_svc
    monkeypatch.setattr(db_svc, "SQLITE_DB_PATH", str(db_file))
    monkeypatch.setenv("ADMIN_USERNAME", "mohit")
    monkeypatch.setenv("ADMIN_PASSWORD", "mohit123")
    init_sqlite_db(db_file)
    with TestClient(app) as client:
        yield client


def test_unauthenticated_blocked(api_client):
    assert api_client.get("/api/farmer/dashboard").status_code == 401
    assert api_client.get("/api/admin/overview").status_code == 401


def test_strict_user_isolation_and_admin_rbac(api_client):
    # 1. Farmer A signs up -> starts with 0 farms & 0 predictions
    r_a = api_client.post("/api/auth/signup", json={
        "full_name": "Kiran Patel", "username": "kiran01", "phone": "999", "district": "Amreli", "password": "pass1234"
    })
    assert r_a.status_code == 200
    tok_a = r_a.json()["token"]
    hdr_a = {"Authorization": f"Bearer {tok_a}"}

    dash_a0 = api_client.get("/api/farmer/dashboard", headers=hdr_a).json()
    assert dash_a0["user"]["full_name"] == "Kiran Patel"
    assert dash_a0["farms"] == []
    assert dash_a0["predictions"] == []

    # 2. Farmer A saves a farm
    create_a = api_client.post("/api/farmer/farms", headers=hdr_a, json={
        "farm_name": "Kiran Plot 1", "state": "Gujarat", "district": "Amreli", "area_ha": 2.0, "area_acres": 4.94
    })
    assert create_a.status_code == 200
    farm_id_a = create_a.json()["farm_id"]

    dash_a1 = api_client.get("/api/farmer/dashboard", headers=hdr_a).json()
    assert len(dash_a1["farms"]) == 1
    assert dash_a1["farms"][0]["farm_name"] == "Kiran Plot 1"

    # 3. Farmer B signs up -> sees ZERO farms (never sees Kiran's farm)
    r_b = api_client.post("/api/auth/signup", json={
        "full_name": "Vijay Jadeja", "username": "vijay02", "phone": "888", "district": "Rajkot", "password": "pass1234"
    })
    assert r_b.status_code == 200
    tok_b = r_b.json()["token"]
    hdr_b = {"Authorization": f"Bearer {tok_b}"}

    dash_b = api_client.get("/api/farmer/dashboard", headers=hdr_b).json()
    assert dash_b["user"]["full_name"] == "Vijay Jadeja"
    assert dash_b["farms"] == []
    assert dash_b["predictions"] == []

    # 4. Farmer B cannot delete Farmer A's farm or access Admin API
    assert api_client.delete(f"/api/farmer/farms/{farm_id_a}", headers=hdr_b).status_code == 403
    assert api_client.get("/api/admin/overview", headers=hdr_b).status_code == 403

    # 5. Admin logs in with mohit / mohit123
    r_adm = api_client.post("/api/auth/login", json={"role": "admin", "username": "mohit", "password": "mohit123"})
    assert r_adm.status_code == 200
    hdr_adm = {"Authorization": f"Bearer {r_adm.json()['token']}"}

    ov = api_client.get("/api/admin/overview", headers=hdr_adm).json()
    assert ov["kpis"]["total_farmers"] == 2
    assert ov["kpis"]["total_farms"] == 1
    assert all("password_hash" not in u for u in ov["users"])

    # 6. Admin deactivates Farmer A -> Farmer A's token immediately rejected
    uid_a = r_a.json()["user"]["id"]
    tog = api_client.post(f"/api/admin/users/{uid_a}/toggle", headers=hdr_adm)
    assert tog.status_code == 200 and tog.json()["is_active"] is False
    assert api_client.get("/api/farmer/dashboard", headers=hdr_a).status_code == 401
