"""Authentication, CSRF protection, role-based access control, and validation helpers."""

from __future__ import annotations

import hmac
import re
import secrets
from functools import wraps

from flask import g, jsonify, redirect, render_template, request, session, url_for

from database.db import db_session
from models.user import User

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
PINCODE_RE = re.compile(r"^[A-Za-z0-9\- ]{4,10}$")


def clean_str(value: object, max_len: int = 255) -> str:
    if value is None:
        return ""
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", str(value)).strip()
    return text[:max_len]


def is_valid_email(email: str) -> bool:
    return bool(email and len(email) <= 190 and EMAIL_RE.match(email))


def is_valid_phone(phone: str) -> bool:
    digits = re.sub(r"\D", "", phone or "")
    return 8 <= len(digits) <= 15


def is_valid_pincode(pincode: str) -> bool:
    return bool(pincode and PINCODE_RE.match(pincode))


def parse_optional_float(value: object) -> tuple[float | None, bool]:
    if value is None or str(value).strip() == "":
        return None, True
    try:
        return float(str(value).strip()), True
    except (ValueError, TypeError):
        return None, False


def parse_int(value: object) -> tuple[int | None, bool]:
    try:
        return int(str(value).strip()), True
    except (ValueError, TypeError):
        return None, False


def get_csrf_token() -> str:
    token = session.get("csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["csrf_token"] = token
    return token


def verify_csrf_request():
    """Validate CSRF token on state-changing HTTP methods."""
    if request.method in ("GET", "HEAD", "OPTIONS", "TRACE"):
        return None

    expected = session.get("csrf_token")
    provided = request.headers.get("X-CSRF-Token")
    if not provided:
        provided = request.form.get("csrf_token")
    if not provided:
        json_body = request.get_json(silent=True)
        if isinstance(json_body, dict):
            provided = json_body.get("csrf_token")

    if not expected or not provided or not hmac.compare_digest(str(expected), str(provided)):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Invalid or missing CSRF token. Please refresh the page."}), 403
        return render_template(
            "info_page.html",
            page_title="Security Verification Failed",
            page_subtitle="Your form security token expired or was missing.",
            page_body="Please return to the previous page, refresh, and try submitting your request again.",
        ), 403
    return None


def get_current_user() -> User | None:
    if hasattr(g, "_current_user_checked"):
        return g._current_user

    g._current_user_checked = True
    g._current_user = None
    user_id = session.get("user_id")
    if not user_id:
        return None

    user = db_session.get(User, user_id)
    if not user or not user.is_active:
        session.pop("user_id", None)
        session.pop("role", None)
        session.pop("full_name", None)
        return None

    g._current_user = user
    return user


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = get_current_user()
        if not user:
            if request.path.startswith("/api/"):
                return jsonify({"error": "Authentication required."}), 401
            return redirect(url_for("auth.login_page", next=request.path))
        return fn(*args, **kwargs)

    return wrapper


def role_required(*allowed_roles: str):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            user = get_current_user()
            if not user:
                if request.path.startswith("/api/"):
                    return jsonify({"error": "Authentication required."}), 401
                return redirect(url_for("auth.login_page", next=request.path))
            if user.role not in allowed_roles:
                if request.path.startswith("/api/"):
                    return (
                        jsonify(
                            {
                                "error": "Access denied. You do not have permission for this resource."
                            }
                        ),
                        403,
                    )
                return (
                    render_template(
                        "info_page.html",
                        page_title="Access Denied (403)",
                        page_subtitle="You do not have permission to view this page.",
                        page_body=(
                            f"Your signed-in role ({user.role}) does not have access to this portal. "
                            "Please switch to an authorized account or return to your dashboard."
                        ),
                    ),
                    403,
                )
            return fn(*args, **kwargs)

        return wrapper

    return decorator


def dashboard_url_for_role(role: str) -> str:
    if role == "admin":
        return url_for("admin.admin_dashboard_page")
    if role == "pharmacy":
        return url_for("pharmacy.pharmacy_dashboard_page")
    return url_for("user.user_dashboard_page")
