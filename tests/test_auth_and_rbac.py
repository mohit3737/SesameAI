"""
Authentication, Role-Based Access Control (RBAC), and Portal Isolation Tests for SesameAI.
Tests all 10 required security and portal scenarios.
"""
from __future__ import annotations

from datetime import datetime, timezone
import pytest

import config
from database.init_db import init_sqlite_db
from services.auth_service import (
    authenticate_user,
    bootstrap_admin_from_env,
    is_session_valid,
    register_farmer,
)
from services.database_service import (
    admin_get_audit_logs,
    admin_list_users,
    admin_set_user_active,
    get_farm_by_id,
    get_recent_predictions,
    get_saved_farms,
    save_farm,
    save_prediction_record,
)


@pytest.fixture()
def isolated_db(tmp_path, monkeypatch):
    """Use a fresh temporary SQLite DB for every RBAC test."""
    db_file = tmp_path / "test_sesameai.db"
    monkeypatch.setattr(config, "SQLITE_DB_PATH", str(db_file))
    import services.database_service as db_svc
    monkeypatch.setattr(db_svc, "SQLITE_DB_PATH", str(db_file))
    init_sqlite_db(db_file)
    return db_file


def test_farmer_registration_and_login(isolated_db):
    ok, _, user = register_farmer("ramesh01", "Rameshbhai Patel", "9876543210", "secret123", "gu")
    assert ok is True
    assert user["role"] == "farmer"

    # Farmer can log in to farmer portal
    ok_l, _, u_l = authenticate_user("ramesh01", "secret123", required_role="farmer")
    assert ok_l is True
    assert u_l["id"] == user["id"]

    # Farmer CANNOT log in as admin
    ok_a, _, u_a = authenticate_user("ramesh01", "secret123", required_role="admin")
    assert ok_a is False
    assert u_a is None


def test_admin_bootstrap_and_login(isolated_db, monkeypatch):
    monkeypatch.setenv("ADMIN_USERNAME", "superadmin")
    monkeypatch.setenv("ADMIN_PASSWORD", "StrongAdminPass!99")

    ok_boot, _ = bootstrap_admin_from_env()
    assert ok_boot is True

    ok_adm, _, adm = authenticate_user("superadmin", "StrongAdminPass!99", required_role="admin")
    assert ok_adm is True
    assert adm["role"] == "admin"
    assert "password_hash" not in adm


def test_farmer_data_isolation_and_admin_access(isolated_db, monkeypatch):
    monkeypatch.setenv("ADMIN_USERNAME", "sysadmin")
    monkeypatch.setenv("ADMIN_PASSWORD", "AdminPass!123")
    bootstrap_admin_from_env()
    _, _, adm = authenticate_user("sysadmin", "AdminPass!123", required_role="admin")

    _, _, f1 = register_farmer("farmer_a", "Farmer A", "111", "pass1234")
    _, _, f2 = register_farmer("farmer_b", "Farmer B", "222", "pass1234")

    fid_a = save_farm("Plot A", 22.1, 70.8, None, "Manual", "Gujarat", "Rajkot", user_id=f1["id"])
    fid_b = save_farm("Plot B", 23.1, 72.5, None, "Manual", "Gujarat", "Mehsana", user_id=f2["id"])

    save_prediction_record({
        "user_id": f1["id"], "farm_id": fid_a, "farm_name": "Plot A",
        "suitability_class": "Suitable", "predicted_yield_kg_ha": 850.0,
        "predicted_production_kg": 1700.0, "weather_risk_level": "Low", "model_version": "v1",
    })
    save_prediction_record({
        "user_id": f2["id"], "farm_id": fid_b, "farm_name": "Plot B",
        "suitability_class": "Moderately Suitable", "predicted_yield_kg_ha": 650.0,
        "predicted_production_kg": 1300.0, "weather_risk_level": "Moderate", "model_version": "v1",
    })

    # Farmer A sees ONLY Plot A
    farms_a = get_saved_farms(user_id=f1["id"], role="farmer")
    assert len(farms_a) == 1 and farms_a[0]["farm_name"] == "Plot A"

    preds_a = get_recent_predictions(user_id=f1["id"], role="farmer")
    assert len(preds_a) == 1 and preds_a[0]["farm_name"] == "Plot A"

    # Farmer A cannot access Farmer B's farm by ID
    with pytest.raises(PermissionError):
        get_farm_by_id(fid_b, user_id=f1["id"], role="farmer")

    # Farmer cannot call admin functions
    with pytest.raises(PermissionError):
        admin_list_users("farmer")
    with pytest.raises(PermissionError):
        admin_get_audit_logs("farmer")

    # Admin sees all users, farms, predictions
    all_users = admin_list_users("admin")
    assert len(all_users) == 3
    assert all("password_hash" not in u for u in all_users)
    assert len(get_saved_farms(role="admin")) == 2
    assert len(get_recent_predictions(role="admin")) == 2


def test_deactivated_user_and_session_expiry(isolated_db, monkeypatch):
    monkeypatch.setenv("ADMIN_USERNAME", "sysadmin")
    monkeypatch.setenv("ADMIN_PASSWORD", "AdminPass!123")
    bootstrap_admin_from_env()
    _, _, adm = authenticate_user("sysadmin", "AdminPass!123", required_role="admin")
    _, _, f1 = register_farmer("farmer_x", "Farmer X", "333", "pass1234")

    now_ep = datetime.now(timezone.utc).timestamp()
    assert is_session_valid(f1, now_ep)[0] is True

    # Expired session rejected
    expired_ep = now_ep - (config.SESSION_TIMEOUT_MINUTES * 60 + 10)
    assert is_session_valid(f1, expired_ep)[0] is False

    # Admin deactivates farmer_x -> logged to audit_logs & active session invalidated
    admin_set_user_active("admin", adm["id"], adm["username"], f1["id"], False)
    assert is_session_valid(f1, now_ep)[0] is False

    ok_login, msg, _ = authenticate_user("farmer_x", "pass1234", required_role="farmer")
    assert ok_login is False and "deactivated" in msg.lower()

    logs = admin_get_audit_logs("admin")
    assert any(l["action"] == "USER_DEACTIVATED" for l in logs)
