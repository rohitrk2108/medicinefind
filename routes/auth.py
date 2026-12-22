"""Authentication routes: registration, login, logout, and session inspection."""

from __future__ import annotations

import secrets
from decimal import Decimal

from flask import Blueprint, jsonify, redirect, render_template, request, session, url_for
from sqlalchemy import func

from database.db import db_session
from models.pharmacy import Pharmacy, resolve_manual_location_coords
from models.user import User
from routes.security import (
    clean_str,
    dashboard_url_for_role,
    get_csrf_token,
    get_current_user,
    is_valid_email,
    is_valid_phone,
    is_valid_pincode,
    parse_optional_float,
)

auth_bp = Blueprint("auth", __name__)


@auth_bp.get("/login")
def login_page():
    user = get_current_user()
    if user:
        return redirect(dashboard_url_for_role(user.role))
    return render_template("login.html")


@auth_bp.get("/register")
def register_page():
    user = get_current_user()
    if user:
        return redirect(dashboard_url_for_role(user.role))
    reg_type = request.args.get("type", "customer")
    if reg_type not in ("customer", "pharmacy"):
        reg_type = "customer"
    return render_template("register.html", initial_type=reg_type)


@auth_bp.get("/api/csrf-token")
def csrf_token_endpoint():
    return jsonify({"csrf_token": get_csrf_token()}), 200


@auth_bp.post("/api/register")
def api_register():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        data = request.form.to_dict()

    role = clean_str(data.get("role") or data.get("account_type") or "customer", 20).lower()
    if role == "admin":
        return jsonify({"error": "Administrator accounts cannot be self-registered."}), 403
    if role not in ("customer", "pharmacy"):
        return jsonify({"error": "Invalid account role. Choose 'customer' or 'pharmacy'."}), 400

    full_name = clean_str(data.get("full_name") or data.get("owner_name"), 120)
    email = clean_str(data.get("email"), 190).lower()
    phone = clean_str(data.get("phone") or data.get("mobile_number"), 20)
    password = data.get("password") or ""
    confirm_password = data.get("confirm_password") or ""
    address = clean_str(data.get("address"), 255)
    city = clean_str(data.get("city"), 100)
    pincode = clean_str(data.get("pincode"), 12)

    errors: list[str] = []
    if len(full_name) < 2:
        errors.append("Full name must be at least 2 characters.")
    if not is_valid_email(email):
        errors.append("Please enter a valid email address.")
    if not is_valid_phone(phone):
        errors.append("Please enter a valid phone/mobile number (8-15 digits).")
    if not isinstance(password, str) or len(password) < 8:
        errors.append("Password must be at least 8 characters long.")
    if password != confirm_password:
        errors.append("Password and confirm password do not match.")
    if len(address) < 4:
        errors.append("Please enter your full street address.")
    if len(city) < 2:
        errors.append("Please enter your city.")
    if not is_valid_pincode(pincode):
        errors.append("Please enter a valid PIN/postal code (4-10 characters).")

    pharmacy_name = clean_str(data.get("pharmacy_name"), 160)
    registration_number = clean_str(data.get("registration_number"), 80)
    pharmacy_phone = clean_str(data.get("pharmacy_phone") or phone, 20)
    pharmacy_email = clean_str(data.get("pharmacy_email") or email, 190).lower()
    lat_val, lat_ok = parse_optional_float(data.get("latitude"))
    lng_val, lng_ok = parse_optional_float(data.get("longitude"))

    if role == "pharmacy":
        if len(pharmacy_name) < 3:
            errors.append("Pharmacy name must be at least 3 characters.")
        if len(registration_number) < 4:
            errors.append("Pharmacy registration or license number is required.")
        if not is_valid_phone(pharmacy_phone):
            errors.append("Please provide a valid pharmacy phone number.")
        if not is_valid_email(pharmacy_email):
            errors.append("Please provide a valid pharmacy contact email.")
        if not lat_ok or not lng_ok:
            errors.append("Latitude and longitude must be valid decimal numbers.")
        if lat_val is not None and not (-90 <= lat_val <= 90):
            errors.append("Latitude must be between -90 and 90.")
        if lng_val is not None and not (-180 <= lng_val <= 180):
            errors.append("Longitude must be between -180 and 180.")

    if errors:
        return jsonify({"error": errors[0], "errors": errors}), 400

    existing_user = (
        db_session.query(User)
        .filter(func.lower(User.email) == email)
        .first()
    )
    if existing_user:
        return jsonify({"error": "An account with this email address already exists."}), 409

    if role == "pharmacy":
        existing_reg = (
            db_session.query(Pharmacy)
            .filter(func.lower(Pharmacy.registration_number) == registration_number.lower())
            .first()
        )
        if existing_reg:
            return (
                jsonify(
                    {
                        "error": "A pharmacy with this registration/license number is already registered."
                    }
                ),
                409,
            )

    new_user = User(
        full_name=full_name,
        email=email,
        phone=phone,
        address=address,
        city=city,
        pincode=pincode,
        role=role,
        is_active=True,
    )
    new_user.set_password(password)
    db_session.add(new_user)
    db_session.flush()

    created_pharmacy = None
    if role == "pharmacy":
        if lat_val is None or lng_val is None:
            resolved = (
                resolve_manual_location_coords(pincode)
                or resolve_manual_location_coords(address)
                or resolve_manual_location_coords(city)
            )
            if resolved:
                lat_val, lng_val, _ = resolved

        created_pharmacy = Pharmacy(
            owner_user_id=new_user.id,
            pharmacy_name=pharmacy_name,
            phone=pharmacy_phone,
            email=pharmacy_email,
            address=address,
            city=city,
            pincode=pincode,
            latitude=Decimal(f"{lat_val:.6f}") if lat_val is not None else None,
            longitude=Decimal(f"{lng_val:.6f}") if lng_val is not None else None,
            registration_number=registration_number,
            approval_status="pending",
            is_verified=False,
        )
        db_session.add(created_pharmacy)

    db_session.commit()

    message = (
        "Pharmacy registration submitted! Your account is pending administrator approval before inventory becomes publicly visible."
        if role == "pharmacy"
        else "Registration successful! You can now sign in to your MedFind account."
    )
    return (
        jsonify(
            {
                "message": message,
                "user": new_user.to_dict(),
                "pharmacy": created_pharmacy.to_dict() if created_pharmacy else None,
                "redirect_url": url_for("auth.login_page", registered="1", role=role),
            }
        ),
        201,
    )


@auth_bp.post("/api/login")
def api_login():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        data = request.form.to_dict()

    email = clean_str(data.get("email"), 190).lower()
    password = data.get("password") or ""

    if not is_valid_email(email) or not isinstance(password, str) or not password:
        return jsonify({"error": "Please enter a valid email address and password."}), 400

    user = (
        db_session.query(User)
        .filter(func.lower(User.email) == email)
        .first()
    )
    if not user or not user.check_password(password):
        return jsonify({"error": "Invalid email address or password."}), 401

    if not user.is_active:
        return (
            jsonify(
                {
                    "error": "Your account has been deactivated. Please contact the platform administrator."
                }
            ),
            403,
        )

    # Rotate CSRF token on login while setting authenticated session
    session.clear()
    session["csrf_token"] = secrets.token_urlsafe(32)
    session["user_id"] = user.id
    session["role"] = user.role
    session["full_name"] = user.full_name
    session.permanent = True

    pharmacy = None
    if user.role == "pharmacy":
        pharm_obj = (
            db_session.query(Pharmacy)
            .filter(Pharmacy.owner_user_id == user.id)
            .first()
        )
        pharmacy = pharm_obj.to_dict() if pharm_obj else None

    next_url = clean_str(data.get("next"), 255)
    if next_url and next_url.startswith("/") and not next_url.startswith("//"):
        redirect_url = next_url
    else:
        redirect_url = dashboard_url_for_role(user.role)

    return (
        jsonify(
            {
                "message": f"Welcome back, {user.full_name}!",
                "user": user.to_dict(),
                "pharmacy": pharmacy,
                "redirect_url": redirect_url,
                "csrf_token": session["csrf_token"],
            }
        ),
        200,
    )


@auth_bp.post("/api/logout")
def api_logout():
    session.clear()
    session["csrf_token"] = secrets.token_urlsafe(32)
    return jsonify({"message": "Logged out successfully.", "redirect_url": url_for("user.index_page")}), 200


@auth_bp.post("/logout")
def logout_form():
    session.clear()
    session["csrf_token"] = secrets.token_urlsafe(32)
    return redirect(url_for("user.index_page"))


@auth_bp.get("/api/auth/me")
def api_auth_me():
    user = get_current_user()
    if not user:
        return jsonify({"error": "Not authenticated."}), 401
    pharmacy = None
    if user.role == "pharmacy":
        p = db_session.query(Pharmacy).filter(Pharmacy.owner_user_id == user.id).first()
        pharmacy = p.to_dict() if p else None
    return jsonify({"user": user.to_dict(), "pharmacy": pharmacy}), 200
