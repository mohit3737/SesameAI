"""
Formatting, session-state, and data-transparency badge helpers for SesameAI.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from config import DATA_STATUS


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def format_value(val: Any, unit: str = "", decimals: int = 1) -> str:
    """Format a numeric or string value cleanly, returning 'Unavailable' when None."""
    if val is None or val == "":
        return "Unavailable"
    if isinstance(val, (int, float)):
        if isinstance(val, float):
            formatted = f"{val:,.{decimals}f}"
        else:
            formatted = f"{val:,}"
        return f"{formatted} {unit}".strip()
    return f"{val} {unit}".strip()


def status_badge_html(status: str) -> str:
    """Return a styled HTML pill badge for data provenance status."""
    palette = {
        DATA_STATUS["LIVE_API"]: ("#DCFCE7", "#166534", "#86EFAC"),
        DATA_STATUS["HISTORICAL"]: ("#E0F2FE", "#075985", "#7DD3FC"),
        DATA_STATUS["MODELLED"]: ("#FEF3C7", "#92400E", "#FCD34D"),
        DATA_STATUS["FARMER_ENTERED"]: ("#EDE9FE", "#5B21B6", "#C4B5FD"),
        DATA_STATUS["DEMO"]: ("#FFF7ED", "#9A3412", "#FDBA74"),
        DATA_STATUS["UNAVAILABLE"]: ("#F1F5F9", "#475569", "#CBD5E1"),
    }
    bg, fg, border = palette.get(status, ("#F1F5F9", "#334155", "#CBD5E1"))
    return (
        f'<span style="display:inline-block;padding:2px 8px;border-radius:9999px;'
        f'font-size:0.72rem;font-weight:600;background:{bg};color:{fg};'
        f'border:1px solid {border};letter-spacing:0.01em;">{status}</span>'
    )
