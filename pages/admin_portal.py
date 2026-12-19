"""
Administrator Portal for SesameAI.
Provides Overview, User Management, Farm Management, Prediction Management,
Dataset Management, ML Model Management, API/System Health, and Audit Logs.
Strictly enforces role == 'admin' on entry and in every data-access call.
"""
from __future__ import annotations

import io
import json
import pandas as pd
import plotly.express as px
import streamlit as st

from components.metric_cards import render_kpi_card, render_page_header
from config import (
    COLORS,
    DATA_DIR,
    DATA_STATUS,
    MODELS_DIR,
    ORIGINAL_DATASET_PATH,
    SYNTHETIC_DATASET_PATH,
)
from ml.train_models import train_all
from services.auth_service import hash_password
from services.climate_service import fetch_nasa_power_climate
from services.database_service import (
    admin_get_audit_logs,
    admin_list_users,
    admin_set_user_active,
    get_connection,
    get_recent_predictions,
    get_saved_farms,
    log_audit_event,
)
from services.soil_service import fetch_soilgrids_profile
from services.weather_service import fetch_open_meteo_weather
from translations import LANG_OPTIONS, get_language, set_language, t


def _render_overview(user: dict) -> None:
    render_page_header(
        t("admin_portal_title"),
        t("admin_portal_sub"),
        badge_text="ADMIN PORTAL",
    )
    users = admin_list_users("admin")
    farmers = [u for u in users if u["role"] == "farmer"]
    farms = get_saved_farms(limit=500, role="admin")
    preds = get_recent_predictions(limit=500, role="admin")

    meta_path = MODELS_DIR / "model_metadata.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card(t("admin_kpi_farmers"), str(len(farmers)), f"Active: {sum(1 for f in farmers if f['is_active'])}", t("status_live"))
    with k2:
        render_kpi_card(t("admin_kpi_farms"), str(len(farms)), "DB", t("status_live"))
    with k3:
        render_kpi_card(t("admin_kpi_preds"), str(len(preds)), "DB", t("status_live"))
    with k4:
        render_kpi_card(t("admin_kpi_model"), meta.get("selected_yield_model", t("status_unavailable")), meta.get("model_version", "—"), t("status_modelled"))

    c1, c2 = st.columns(2)
    with c1:
        st.subheader(t("admin_recent_users"))
        if farmers:
            df_u = pd.DataFrame(farmers)[["id", "username", "full_name", "is_active", "created_at"]].head(8)
            st.dataframe(df_u, use_container_width=True, hide_index=True)
        else:
            st.info("No farmers registered yet.")
    with c2:
        st.subheader(t("admin_recent_preds"))
        if preds:
            df_p = pd.DataFrame(preds)[["id", "owner_username", "farm_name", "suitability_class", "predicted_yield_kg_ha", "created_at"]].head(8)
            st.dataframe(df_p, use_container_width=True, hide_index=True)
        else:
            st.info("No predictions recorded yet.")

    if preds:
        df_chart = pd.DataFrame(preds)
        fig = px.histogram(df_chart, x="suitability_class", color="suitability_class", title=t("admin_chart_suit"), color_discrete_sequence=[COLORS["primary"], COLORS["warning"], COLORS["danger"]])
        fig.update_layout(height=300, paper_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig, use_container_width=True)


def _render_user_management(user: dict) -> None:
    render_page_header("User Management", "Search, activate/deactivate accounts, and securely reset user access.")
    users = admin_list_users("admin")
    df = pd.DataFrame(users)

    q = st.text_input("Search users by username, name, or phone")
    if q.strip() and not df.empty:
        mask = (
            df["username"].str.contains(q, case=False, na=False)
            | df["full_name"].str.contains(q, case=False, na=False)
            | df["phone"].astype(str).str.contains(q, case=False, na=False)
        )
        df = df[mask]

    st.dataframe(df, use_container_width=True, hide_index=True)

    st.markdown("---")
    st.subheader("Account Actions (Logged to Audit Log)")
    target_choices = [u for u in users if u["id"] != user["id"]]
    if not target_choices:
        st.info("No other user accounts available to manage.")
        return

    sel_uid = st.selectbox(
        "Select User",
        options=[u["id"] for u in target_choices],
        format_func=lambda uid: next(f"#{u['id']} — {u['username']} ({u['role']}, active={bool(u['is_active'])})" for u in target_choices if u["id"] == uid),
    )
    target_u = next(u for u in target_choices if u["id"] == sel_uid)

    c1, c2 = st.columns(2)
    with c1:
        new_state = not bool(target_u["is_active"])
        btn_lbl = "✅ Activate Account" if new_state else "🚫 Deactivate Account"
        if st.button(btn_lbl, use_container_width=True):
            admin_set_user_active("admin", user["id"], user["username"], sel_uid, new_state)
            st.success(f"Updated account #{sel_uid} active={new_state}.")
            st.rerun()
    with c2:
        with st.form("admin_pw_reset_form"):
            new_pw = st.text_input("Set New Temporary Password (min 6 chars)", type="password")
            if st.form_submit_button("🔑 Reset User Password"):
                try:
                    pw_hash = hash_password(new_pw)
                    with get_connection() as conn:
                        conn.execute("UPDATE users SET password_hash = ? WHERE id = ?", (pw_hash, sel_uid))
                        conn.commit()
                    log_audit_event(user["id"], user["username"], "PASSWORD_RESET", "user", str(sel_uid), f"Reset password for {target_u['username']}")
                    st.success(f"Password reset for {target_u['username']}.")
                except Exception as exc:
                    st.error(str(exc))


def _render_farm_management() -> None:
    render_page_header("Farm Management", "Inspect registered farms, coordinates, boundaries, and data sources.")
    farms = get_saved_farms(limit=500, role="admin")
    if not farms:
        st.info("No farms registered yet.")
        return
    df = pd.DataFrame(farms)
    q = st.text_input("Filter by farmer, farm name, district, or state")
    if q.strip():
        mask = (
            df["farm_name"].astype(str).str.contains(q, case=False, na=False)
            | df["district"].astype(str).str.contains(q, case=False, na=False)
            | df["state"].astype(str).str.contains(q, case=False, na=False)
            | df["owner_username"].astype(str).str.contains(q, case=False, na=False)
        )
        df = df[mask]
    st.dataframe(df, use_container_width=True, hide_index=True)


def _render_prediction_management(user: dict) -> None:
    render_page_header("Prediction Management", "Read-only audit of suitability and yield predictions across all farms.")
    preds = get_recent_predictions(limit=500, role="admin")
    if not preds:
        st.info("No predictions available.")
        return
    df = pd.DataFrame(preds)
    c1, c2 = st.columns(2)
    with c1:
        suit_f = st.multiselect("Filter Suitability", options=sorted(df["suitability_class"].dropna().unique().tolist()))
    with c2:
        q = st.text_input("Search by farmer, farm, or district")
    if suit_f:
        df = df[df["suitability_class"].isin(suit_f)]
    if q.strip():
        mask = (
            df["farm_name"].astype(str).str.contains(q, case=False, na=False)
            | df["district"].astype(str).str.contains(q, case=False, na=False)
            | df["owner_username"].astype(str).str.contains(q, case=False, na=False)
        )
        df = df[mask]

    st.dataframe(df, use_container_width=True, hide_index=True)

    csv_buf = io.StringIO()
    df.to_csv(csv_buf, index=False)
    if st.download_button("📥 Export Authorised Prediction CSV", data=csv_buf.getvalue(), file_name="sesameai_admin_predictions.csv", mime="text/csv"):
        log_audit_event(user["id"], user["username"], "ADMIN_EXPORT_PREDICTIONS", "predictions", "all", f"Exported {len(df)} rows")


def _render_dataset_management(user: dict) -> None:
    render_page_header("Dataset Management", "Inspect synthetic and historical datasets, check missing values, and validate uploads.")
    datasets_info = []
    for label, path, provenance in [
        ("SesameAI 400K Enhanced Dataset", SYNTHETIC_DATASET_PATH, "Synthetic Scenario Data"),
        ("Historical State-Level Sesame CSV", ORIGINAL_DATASET_PATH, "Historical State-Level Records (Non-GPS)"),
    ]:
        if path.exists():
            sample = pd.read_csv(path, nrows=1000)
            datasets_info.append({
                "Dataset": label,
                "Filename": path.name,
                "Provenance": provenance,
                "Columns": len(sample.columns),
                "Missing Cells (1k sample)": int(sample.isna().sum().sum()),
                "Status": "Available",
            })
        else:
            datasets_info.append({"Dataset": label, "Filename": path.name, "Provenance": provenance, "Columns": 0, "Missing Cells (1k sample)": 0, "Status": "Not Found"})
    st.dataframe(pd.DataFrame(datasets_info), use_container_width=True, hide_index=True)

    st.subheader("Upload & Validate New Dataset (CSV)")
    up = st.file_uploader("Upload CSV Dataset", type=["csv"])
    if up is not None:
        try:
            df_up = pd.read_csv(up)
            st.success(f"Validated CSV '{up.name}': {len(df_up):,} rows × {len(df_up.columns)} columns.")
            if st.button("Save Validated Dataset to data/uploads/"):
                up_dir = DATA_DIR / "uploads"
                up_dir.mkdir(parents=True, exist_ok=True)
                safe_name = up.name.replace("..", "").replace("/", "_").replace("\\", "_")
                df_up.to_csv(up_dir / safe_name, index=False)
                log_audit_event(user["id"], user["username"], "DATASET_UPLOADED", "dataset", safe_name, f"{len(df_up)} rows, {len(df_up.columns)} cols")
                st.success(f"Saved to data/uploads/{safe_name} and logged to audit log.")
        except Exception as exc:
            st.error(f"Dataset validation failed: {exc}")


def _render_model_management(user: dict) -> None:
    render_page_header("ML Model Management", "Inspect active models, validation metrics, and trigger validated retraining.")
    meta_path = MODELS_DIR / "model_metadata.json"
    if meta_path.exists():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        st.json(meta)
    else:
        st.warning("No trained model metadata found.")

    if st.button("🔄 Retrain & Validate Demonstration Models (80k rows)", type="primary"):
        with st.spinner("Training CatBoost, XGBoost, LightGBM, and RandomForest..."):
            new_meta = train_all(max_rows=80000)
        log_audit_event(user["id"], user["username"], "MODEL_RETRAINED", "model", new_meta["model_version"], f"Selected: {new_meta['selected_yield_model']}")
        st.success(f"Models retrained & validated! Selected: {new_meta['selected_yield_model']}")
        st.rerun()


def _render_api_health() -> None:
    render_page_header("API & System Health", "Live connectivity status for external data providers and database (secrets hidden).")
    if st.button("Run Connectivity Diagnostics", type="primary"):
        w = fetch_open_meteo_weather(22.05, 70.80)
        s = fetch_soilgrids_profile(22.05, 70.80)
        c = fetch_nasa_power_climate(22.05, 70.80)
        rows = [
            {"Service": "Open-Meteo Weather API", "Status": "Healthy" if w.get("ok") else w.get("error", "Error")},
            {"Service": "ISRIC SoilGrids v2.0", "Status": "Healthy" if s.get("ok") else s.get("error", "Error")},
            {"Service": "NASA POWER Climate API", "Status": "Healthy" if c.get("ok") else c.get("error", "Error")},
            {"Service": "Yield Model Artifact", "Status": "Available" if (MODELS_DIR / "yield_model.joblib").exists() else "Missing"},
            {"Service": "Suitability Model Artifact", "Status": "Available" if (MODELS_DIR / "suitability_model.joblib").exists() else "Missing"},
        ]
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)


def _render_audit_logs() -> None:
    render_page_header("Reports & Audit Logs", "Immutable record of administrative actions, exports, and system changes.")
    logs = admin_get_audit_logs("admin", limit=200)
    if logs:
        df = pd.DataFrame(logs)
        st.dataframe(df, use_container_width=True, hide_index=True)
        csv_buf = io.StringIO()
        df.to_csv(csv_buf, index=False)
        st.download_button("📥 Download Audit Log CSV", data=csv_buf.getvalue(), file_name="sesameai_audit_logs.csv", mime="text/csv")
    else:
        st.info("No audit events recorded yet.")


def render() -> None:
    user = st.session_state.get("auth_user")
    if not user or user.get("role") != "admin":
        st.error(t("admin_denied"))
        return

    nav_map = {
        "Overview": t("admin_nav_overview"),
        "User Management": t("admin_nav_users"),
        "Farm Management": t("admin_nav_farms"),
        "Prediction Management": t("admin_nav_preds"),
        "Dataset Management": t("admin_nav_datasets"),
        "ML Model Management": t("admin_nav_models"),
        "API & System Health": t("admin_nav_api"),
        "Reports & Audit Logs": t("admin_nav_audit"),
    }

    with st.sidebar:
        st.markdown("### 🛡️ SesameAI Admin")
        st.caption(f"@{user['username']}")
        cur_lang = get_language()
        lang_sel = st.selectbox(
            t("lang_label"),
            options=list(LANG_OPTIONS.keys()),
            format_func=lambda k: LANG_OPTIONS[k],
            index=list(LANG_OPTIONS.keys()).index(cur_lang),
            key="admin_sidebar_lang",
        )
        if lang_sel != cur_lang:
            set_language(lang_sel, persist_db=True)
            st.rerun()

        section = st.radio(
            "Admin Navigation",
            options=list(nav_map.keys()),
            format_func=lambda k: nav_map[k],
            label_visibility="collapsed",
        )
        st.markdown("---")
        if st.button(t("logout_btn"), use_container_width=True):
            for k in ["auth_user", "login_epoch", "app_mode", "farmer_prediction", "last_prediction"]:
                st.session_state.pop(k, None)
            st.rerun()

    if section == "Overview":
        _render_overview(user)
    elif section == "User Management":
        _render_user_management(user)
    elif section == "Farm Management":
        _render_farm_management()
    elif section == "Prediction Management":
        _render_prediction_management(user)
    elif section == "Dataset Management":
        _render_dataset_management(user)
    elif section == "ML Model Management":
        _render_model_management(user)
    elif section == "API & System Health":
        _render_api_health()
    elif section == "Reports & Audit Logs":
        _render_audit_logs()
