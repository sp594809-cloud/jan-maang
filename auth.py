"""Authentication helpers — PBKDF2 password hashing (stdlib only)."""
from __future__ import annotations

import hashlib
import hmac
import re
import secrets
from typing import Optional

import streamlit as st

from db import create_user, fetch_user_by_mobile, fetch_user_by_id


MOBILE_RE = re.compile(r"^[6-9]\d{9}$")
WARD_RE = re.compile(r"^Ward\s+\d{1,3}$", re.IGNORECASE)


def hash_password(password: str, salt: Optional[str] = None) -> tuple[str, str]:
    """Return (salt_hex, hash_hex) using PBKDF2-HMAC-SHA256."""
    if salt is None:
        salt = secrets.token_hex(16)
    pw_hash = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        120_000,
    ).hex()
    return salt, pw_hash


def verify_password(password: str, salt: str, expected_hash: str) -> bool:
    _, pw_hash = hash_password(password, salt=salt)
    return hmac.compare_digest(pw_hash, expected_hash)


def validate_mobile(mobile: str) -> tuple[bool, str]:
    mobile = mobile.strip()
    if not MOBILE_RE.match(mobile):
        return False, "Enter a valid 10-digit Indian mobile number starting with 6–9."
    return True, mobile


def validate_ward(ward: str) -> tuple[bool, str]:
    ward = ward.strip()
    # Normalise "ward 1" -> "Ward 1"
    if WARD_RE.match(ward):
        parts = ward.split()
        return True, f"Ward {int(parts[1])}"
    # Allow plain number
    if ward.isdigit() and 1 <= int(ward) <= 999:
        return True, f"Ward {int(ward)}"
    return False, "Ward must look like 'Ward 1' or a number such as 1."


def validate_password(password: str) -> tuple[bool, str]:
    if len(password) < 6:
        return False, "Password must be at least 6 characters."
    return True, password


def register(name: str, mobile: str, ward: str, password: str) -> tuple[bool, str]:
    name = name.strip()
    if len(name) < 2:
        return False, "Please enter your full name."
    ok, mobile_or_err = validate_mobile(mobile)
    if not ok:
        return False, mobile_or_err
    ok, ward_or_err = validate_ward(ward)
    if not ok:
        return False, ward_or_err
    ok, pw_or_err = validate_password(password)
    if not ok:
        return False, pw_or_err
    return create_user(name, mobile_or_err, ward_or_err, pw_or_err)


def login(mobile: str, password: str) -> tuple[bool, str]:
    ok, mobile_or_err = validate_mobile(mobile)
    if not ok:
        return False, mobile_or_err
    user = fetch_user_by_mobile(mobile_or_err)
    if not user:
        return False, "No account found for this mobile number."
    if not verify_password(password, user["salt"], user["password_hash"]):
        return False, "Incorrect password."
    st.session_state["user_id"] = user["id"]
    st.session_state["user_name"] = user["name"]
    st.session_state["user_ward"] = user["ward"]
    st.session_state["is_admin"] = bool(user["is_admin"])
    st.session_state["logged_in"] = True
    return True, f"Welcome, {user['name']}!"


def logout() -> None:
    for key in ("user_id", "user_name", "user_ward", "is_admin", "logged_in"):
        st.session_state.pop(key, None)


def current_user() -> Optional[dict]:
    if not st.session_state.get("logged_in"):
        return None
    user = fetch_user_by_id(st.session_state["user_id"])
    if not user:
        logout()
        return None
    return {
        "id": user["id"],
        "name": user["name"],
        "mobile": user["mobile"],
        "ward": user["ward"],
        "is_admin": bool(user["is_admin"]),
    }


def require_login() -> Optional[dict]:
    user = current_user()
    if not user:
        st.warning("Please log in to continue.")
        st.info("Use the **Login / Register** page in the sidebar.")
        return None
    return user
