"""
Custom CSS & Design System for SesameAI Streamlit Interface.
"""
from __future__ import annotations

import streamlit as st
from config import COLORS


def inject_custom_css() -> None:
    """Inject premium agri-tech SaaS styling into Streamlit."""
    st.markdown(
        f"""
        <style>
        /* Global Typography & Canvas (Gujarati / Hindi / Latin Font Stack) */
        html, body, .stApp, button, input, select, textarea {{
            font-family: "Noto Sans Gujarati", "Noto Sans Devanagari", "Nirmala UI", "Shruti", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif !important;
        }}
        .stApp {{
            background-color: {COLORS['background']};
            color: {COLORS['text']};
        }}
        div.stButton > button {{
            min-height: 2.85rem;
            font-size: 1rem;
            border-radius: 10px;
            font-weight: 600;
            white-space: normal !important;
            word-wrap: break-word !important;
            line-height: 1.35 !important;
            padding: 0.45rem 0.85rem !important;
        }}
        section[data-testid="stSidebar"] * {{
            white-space: normal !important;
            word-wrap: break-word !important;
        }}

        /* Main container spacing */
        .block-container {{
            padding-top: 1.5rem;
            padding-bottom: 2.5rem;
            max-width: 1320px;
        }}

        /* Sidebar Branding */
        section[data-testid="stSidebar"] {{
            background-color: #FFFFFF;
            border-right: 1px solid {COLORS['border']};
        }}

        /* Hero / Page Header Card */
        .sesame-hero {{
            background: linear-gradient(135deg, #14532D 0%, #166534 65%, #15803D 100%);
            color: #FFFFFF;
            padding: 1.6rem 2rem;
            border-radius: 14px;
            margin-bottom: 1.25rem;
            box-shadow: 0 4px 14px rgba(20, 83, 45, 0.14);
        }}
        .sesame-hero h1 {{
            color: #FFFFFF !important;
            font-size: 1.75rem;
            font-weight: 700;
            margin: 0 0 0.35rem 0;
            letter-spacing: -0.02em;
        }}
        .sesame-hero p {{
            color: #DCFCE7;
            font-size: 0.96rem;
            margin: 0;
            line-height: 1.5;
        }}

        /* KPI Card */
        .kpi-card {{
            background: {COLORS['surface']};
            border: 1px solid {COLORS['border']};
            border-radius: 12px;
            padding: 1rem 1.15rem;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
            height: 100%;
            transition: box-shadow 0.15s ease;
        }}
        .kpi-card:hover {{
            box-shadow: 0 4px 12px rgba(15, 23, 42, 0.07);
        }}
        .kpi-label {{
            font-size: 0.78rem;
            font-weight: 600;
            color: {COLORS['text_muted']};
            text-transform: uppercase;
            letter-spacing: 0.04em;
            margin-bottom: 0.35rem;
        }}
        .kpi-value {{
            font-size: 1.45rem;
            font-weight: 700;
            color: {COLORS['text']};
            line-height: 1.2;
            margin-bottom: 0.35rem;
        }}
        .kpi-sub {{
            font-size: 0.80rem;
            color: {COLORS['text_muted']};
            margin-bottom: 0.4rem;
        }}

        /* Section Card */
        .section-card {{
            background: {COLORS['surface']};
            border: 1px solid {COLORS['border']};
            border-radius: 12px;
            padding: 1.25rem 1.4rem;
            margin-bottom: 1rem;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
        }}

        /* Demo Warning Banner */
        .demo-banner {{
            background: #FFF7ED;
            border: 1px solid #FDBA74;
            border-left: 4px solid #EA580C;
            color: #9A3412;
            padding: 0.75rem 1rem;
            border-radius: 8px;
            font-size: 0.88rem;
            font-weight: 500;
            margin-bottom: 1rem;
        }}

        /* Primary Button Polish */
        div.stButton > button[kind="primary"] {{
            background-color: {COLORS['primary']};
            border-color: {COLORS['primary']};
            border-radius: 8px;
            font-weight: 600;
        }}
        div.stButton > button[kind="primary"]:hover {{
            background-color: {COLORS['primary_light']};
            border-color: {COLORS['primary_light']};
        }}

        /* Clean Tables */
        [data-testid="stDataFrame"] {{
            border-radius: 10px;
            overflow: hidden;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )
