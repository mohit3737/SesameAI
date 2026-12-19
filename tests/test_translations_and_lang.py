"""
Multilingual & Translation Completeness Tests for SesameAI.
Verifies gu, hi, en key parity, DB language persistence across logout/login,
and localized ML prediction explanations.
"""
from __future__ import annotations

import streamlit as st

import config
from database.init_db import init_sqlite_db
from ml.predict import run_sesame_prediction
from services.auth_service import authenticate_user, register_farmer
from services.database_service import update_user_language
from translations import get_all_bundles, t
from translations.validate import find_missing_translations


def test_translation_key_completeness():
    issues = find_missing_translations()
    assert issues == {}, f"Missing translation keys found: {issues}"
    bundles = get_all_bundles()
    assert set(bundles.keys()) == {"gu", "hi", "en"}
    assert len(bundles["gu"]) >= 120


def test_language_lookup_gu_hi_en(monkeypatch):
    for lang, expected in [
        ("gu", "તમારું ખેતર ક્યાં આવેલું છે?"),
        ("hi", "आपका खेत कहाँ स्थित है?"),
        ("en", "Where is your farm located?"),
    ]:
        monkeypatch.setattr(st, "session_state", {"lang": lang})
        assert t("q1_title") == expected


def test_language_persists_across_logout_and_login(tmp_path, monkeypatch):
    db_file = tmp_path / "test_lang.db"
    monkeypatch.setattr(config, "SQLITE_DB_PATH", str(db_file))
    import services.database_service as db_svc
    monkeypatch.setattr(db_svc, "SQLITE_DB_PATH", str(db_file))
    init_sqlite_db(db_file)

    ok, _, user = register_farmer("guj_farmer", "Kiran Patel", "9988776655", "pass1234", preferred_lang="gu")
    assert ok is True
    assert user["preferred_lang"] == "gu"

    # Farmer switches to Hindi -> saved to DB
    update_user_language(user["id"], "hi")

    # Simulate logout & re-login -> Hindi preference restored
    ok_l, _, relogged = authenticate_user("guj_farmer", "pass1234", required_role="farmer")
    assert ok_l is True
    assert relogged["preferred_lang"] == "hi"


def test_translated_ml_explanations(monkeypatch):
    res = run_sesame_prediction(
        features={"state": "Gujarat", "season": "Kharif", "soil_ph": 7.2, "current_temperature_c": 29.0},
        farm_area_ha=2.0,
    )
    assert res["ok"] is True
    assert len(res["weather_risk"]["reason_keys"]) >= 1

    for lang in ("gu", "hi", "en"):
        monkeypatch.setattr(st, "session_state", {"lang": lang})
        for k, kwargs in res["weather_risk"]["reason_keys"]:
            rendered = t(k, **kwargs)
            assert "[" not in rendered, f"Missing translation for {k} in {lang}"
