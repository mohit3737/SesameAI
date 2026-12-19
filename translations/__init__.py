"""
Central Translation & Language State Manager for SesameAI.
Supports Gujarati (gu), Hindi (hi), and English (en).
"""
from __future__ import annotations

import logging
from typing import Dict
import streamlit as st

from translations.en import EN
from translations.gu import GU
from translations.hi import HI

logger = logging.getLogger(__name__)

LANG_OPTIONS: Dict[str, str] = {
    "gu": "ગુજરાતી",
    "hi": "हिंदी",
    "en": "English",
}

_BUNDLES: Dict[str, Dict[str, str]] = {
    "gu": GU,
    "hi": HI,
    "en": EN,
}

_MISSING_KEY_NOTICE = {
    "gu": "[અનુવાદ ઉપલબ્ધ નથી]",
    "hi": "[अनुवाद उपलब्ध नहीं]",
    "en": "[Translation missing]",
}


def get_language() -> str:
    """Return active language code ('gu', 'hi', or 'en'). Defaults to 'gu'."""
    lang = st.session_state.get("lang", "gu")
    return lang if lang in _BUNDLES else "gu"


def set_language(lang: str, persist_db: bool = True) -> None:
    """
    Update active language in session state and persist to DB for logged-in users.
    """
    if lang not in _BUNDLES:
        lang = "gu"
    st.session_state["lang"] = lang

    if persist_db:
        auth_user = st.session_state.get("auth_user")
        if auth_user and auth_user.get("id"):
            try:
                from services.database_service import update_user_language
                update_user_language(int(auth_user["id"]), lang)
                auth_user["preferred_lang"] = lang
            except Exception as exc:
                logger.warning("Could not persist language to DB: %s", exc)


def t(key: str, **kwargs) -> str:
    """
    Look up a translation key in the active language.
    Never silently falls back to English for missing Gujarati/Hindi keys;
    logs missing keys and displays a localized fallback notice.
    """
    lang = get_language()
    bundle = _BUNDLES.get(lang, GU)
    if key not in bundle:
        logger.warning("Missing translation key '%s' for language '%s'", key, lang)
        return f"{_MISSING_KEY_NOTICE[lang]} ({key})"

    text = bundle[key]
    if kwargs:
        try:
            return text.format(**kwargs)
        except Exception:
            return text
    return text


def get_all_bundles() -> Dict[str, Dict[str, str]]:
    """Return all language dictionaries (used by completeness validator)."""
    return _BUNDLES
