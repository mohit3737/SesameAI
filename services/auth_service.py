"""
Authentication, Password Hashing, Session Validation & Admin Bootstrap for SesameAI.
Never stores plain-text passwords, never hardcodes admin credentials,
and never allows self-assigned admin registration.
"""
from __future__ import annotations

import hashlib
import hmac
import logging
import os
import secrets
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Tuple

from config import SESSION_TIMEOUT_MINUTES, _get_secret
from services.database_service import get_connection, log_audit_event
from utils.helpers import utc_now_iso

logger = logging.getLogger(__name__)


def hash_password(password: str, min_length: int = 6) -> str:
    """Hash a password using PBKDF2-HMAC-SHA256 with a random 16-byte salt."""
    if not password or len(password) < min_length:
        raise ValueError(f"Password must be at least {min_length} characters long.")
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 200_000)
    return f"pbkdf2_sha256${salt}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plain-text password against a stored PBKDF2 hash in constant time."""
    try:
        algo, salt, expected_hex = stored_hash.split("$", 2)
        if algo != "pbkdf2_sha256":
            return False
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 200_000)
        return hmac.compare_digest(dk.hex(), expected_hex)
    except Exception:
        return False


def bootstrap_admin_from_env() -> Tuple[bool, str]:
    """
    Create the initial admin account from environment variables / Streamlit secrets
    if configured and no admin exists yet. Never uses a hardcoded password.
    """
    admin_user = os.getenv("ADMIN_USERNAME") or _get_secret("ADMIN_USERNAME", "")
    admin_pass = os.getenv("ADMIN_PASSWORD") or _get_secret("ADMIN_PASSWORD", "")

    if not admin_user or not admin_pass:
        return False, "Admin credentials are not configured in environment variables or Streamlit secrets."

    try:
        with get_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT id, username, password_hash FROM users WHERE role = 'admin' LIMIT 1")
            existing = cur.fetchone()
            if existing is not None:
                if existing["username"] == admin_user.strip() and not verify_password(admin_pass, existing["password_hash"]):
                    new_hash = hash_password(admin_pass, min_length=1)
                    cur.execute("UPDATE users SET password_hash = ? WHERE id = ?", (new_hash, existing["id"]))
                    conn.commit()
                return True, "Admin account ready."

            pw_hash = hash_password(admin_pass, min_length=1)
            cur.execute(
                """
                INSERT INTO users (username, full_name, phone, role, password_hash, is_active, preferred_lang)
                VALUES (?, ?, ?, 'admin', ?, 1, 'en')
                """,
                (admin_user.strip(), "System Administrator", "", pw_hash),
            )
            conn.commit()
            log_audit_event(None, admin_user.strip(), "ADMIN_BOOTSTRAP", "user", admin_user.strip(), "Initial admin account created from env/secrets.")
            return True, "Initial admin account created."
    except Exception as exc:
        logger.error("Admin bootstrap failed: %s", exc)
        return False, f"Admin bootstrap failed: {exc}"


def register_farmer(
    username: str,
    full_name: str,
    phone: str,
    password: str,
    preferred_lang: str = "gu",
) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
    """
    Register a new Farmer account. Role is strictly hardcoded to 'farmer'.
    """
    uname = (username or "").strip().lower()
    fname = (full_name or "").strip()
    if len(uname) < 3:
        return False, "Username / Phone ID must be at least 3 characters.", None
    if not fname:
        return False, "Please enter your full name.", None

    try:
        pw_hash = hash_password(password)
    except ValueError as exc:
        return False, str(exc), None

    try:
        with get_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT id FROM users WHERE username = ?", (uname,))
            if cur.fetchone() is not None:
                return False, "This username is already registered. Please log in instead.", None

            cur.execute(
                """
                INSERT INTO users (username, full_name, phone, role, password_hash, is_active, preferred_lang)
                VALUES (?, ?, ?, 'farmer', ?, 1, ?)
                """,
                (uname, fname, (phone or "").strip(), pw_hash, preferred_lang),
            )
            uid = cur.lastrowid
            conn.commit()
            user_dict = {
                "id": uid,
                "username": uname,
                "full_name": fname,
                "phone": (phone or "").strip(),
                "role": "farmer",
                "is_active": 1,
                "preferred_lang": preferred_lang,
            }
            return True, "Farmer account registered successfully.", user_dict
    except Exception as exc:
        logger.error("Farmer registration failed: %s", exc)
        return False, f"Registration failed: {exc}", None


def authenticate_user(
    username: str,
    password: str,
    required_role: Optional[str] = None,
) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
    """
    Authenticate user credentials against database.
    Verifies active status and optional required_role server-side.
    Never returns password_hash.
    """
    uname = (username or "").strip().lower() if required_role != "admin" else (username or "").strip()
    if not uname or not password:
        return False, "Please enter both username and password.", None

    try:
        with get_connection() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                SELECT id, username, full_name, phone, role, password_hash, is_active, preferred_lang
                FROM users
                WHERE LOWER(username) = LOWER(?)
                LIMIT 1
                """,
                (uname,),
            )
            row = cur.fetchone()
            if row is None:
                return False, "Invalid username or password.", None

            user = dict(row)
            if not verify_password(password, user["password_hash"]):
                return False, "Invalid username or password.", None

            if int(user["is_active"]) != 1:
                return False, "This account has been deactivated by an administrator.", None

            if required_role and user["role"] != required_role:
                return False, "Access denied for this portal.", None

            cur.execute("UPDATE users SET last_login_at = ? WHERE id = ?", (utc_now_iso(), user["id"]))
            conn.commit()

            safe_user = {
                "id": user["id"],
                "username": user["username"],
                "full_name": user["full_name"],
                "phone": user["phone"],
                "role": user["role"],
                "is_active": user["is_active"],
                "preferred_lang": user.get("preferred_lang") or "gu",
            }
            return True, "Login successful.", safe_user
    except Exception as exc:
        logger.error("Authentication error: %s", exc)
        return False, "Authentication service error.", None


def is_session_valid(auth_user: Optional[Dict[str, Any]], login_epoch: Optional[float]) -> Tuple[bool, str]:
    """Check session timeout and verify in DB that user is still active."""
    if not auth_user or not login_epoch:
        return False, "Not logged in."

    now_epoch = datetime.now(timezone.utc).timestamp()
    if (now_epoch - float(login_epoch)) > (SESSION_TIMEOUT_MINUTES * 60):
        return False, "Your session has expired. Please log in again."

    try:
        with get_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT is_active, role FROM users WHERE id = ?", (auth_user["id"],))
            row = cur.fetchone()
            if row is None or int(row["is_active"]) != 1:
                return False, "Account is inactive or no longer exists."
            if row["role"] != auth_user["role"]:
                return False, "Session role mismatch."
        return True, "Valid session."
    except Exception as exc:
        logger.error("Session validation error: %s", exc)
        return False, "Session validation failed."
