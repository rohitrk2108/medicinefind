"""Public landing/info pages, live statistics, and customer dashboard routes."""

from __future__ import annotations

from flask import Blueprint, jsonify, redirect, render_template, request
from sqlalchemy import func

from database.db import db_session
from models.inventory import PharmacyInventory
from models.medicine import Medicine, SearchHistory
from models.pharmacy import Pharmacy
from routes.security import (
    clean_str,
    dashboard_url_for_role,
    get_current_user,
    is_valid_phone,
    is_valid_pincode,
    login_required,
)

user_bp = Blueprint("user", __name__)


def _compute_platform_stats() -> dict:
    approved_pharmacies = (
        db_session.query(func.count(Pharmacy.id))
        .filter(Pharmacy.approval_status == "approved")
        .scalar()
        or 0
    )
    medicines_listed = db_session.query(func.count(Medicine.id)).scalar() or 0
    locations_covered = (
        db_session.query(func.count(func.distinct(Pharmacy.pincode)))
        .filter(Pharmacy.approval_status == "approved")
        .scalar()
        or 0
    )
    stock_records = (
        db_session.query(func.count(PharmacyInventory.id))
        .join(Pharmacy, Pharmacy.id == PharmacyInventory.pharmacy_id)
        .filter(Pharmacy.approval_status == "approved")
        .scalar()
        or 0
    )
    return {
        "registered_pharmacies": int(approved_pharmacies),
        "medicines_listed": int(medicines_listed),
        "locations_covered": int(locations_covered),
        "stock_records": int(stock_records),
    }


@user_bp.get("/")
def index_page():
    stats = _compute_platform_stats()
    categories = [
        row[0]
        for row in db_session.query(Medicine.category)
        .distinct()
        .order_by(Medicine.category.asc())
        .all()
    ]
    sample_queries = ["Dolo 650", "Paracetamol", "Cetirizine", "Amoxicillin"]
    return render_template(
        "index.html",
        stats=stats,
        categories=categories,
        sample_queries=sample_queries,
    )


@user_bp.get("/api/stats")
def api_stats():
    return jsonify(_compute_platform_stats()), 200


@user_bp.get("/dashboard")
@login_required
def user_dashboard_page():
    user = get_current_user()
    if user and user.role != "customer":
        return redirect(dashboard_url_for_role(user.role))
    return render_template("user_dashboard.html")


@user_bp.get("/api/user/profile")
@login_required
def api_get_profile():
    user = get_current_user()
    return jsonify({"user": user.to_dict()}), 200


@user_bp.put("/api/user/profile")
@login_required
def api_update_profile():
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    full_name = clean_str(data.get("full_name"), 120)
    phone = clean_str(data.get("phone"), 20)
    address = clean_str(data.get("address"), 255)
    city = clean_str(data.get("city"), 100)
    pincode = clean_str(data.get("pincode"), 12)

    if len(full_name) < 2:
        return jsonify({"error": "Full name must be at least 2 characters."}), 400
    if not is_valid_phone(phone):
        return jsonify({"error": "Please provide a valid phone number."}), 400
    if len(address) < 4:
        return jsonify({"error": "Please provide a valid address."}), 400
    if len(city) < 2:
        return jsonify({"error": "Please provide a valid city."}), 400
    if not is_valid_pincode(pincode):
        return jsonify({"error": "Please provide a valid PIN code."}), 400

    user.full_name = full_name
    user.phone = phone
    user.address = address
    user.city = city
    user.pincode = pincode
    db_session.commit()
    return jsonify({"message": "Profile updated successfully.", "user": user.to_dict()}), 200


@user_bp.get("/api/user/history")
@login_required
def api_user_history():
    user = get_current_user()
    records = (
        db_session.query(SearchHistory)
        .filter(SearchHistory.user_id == user.id)
        .order_by(SearchHistory.searched_at.desc())
        .limit(12)
        .all()
    )
    return jsonify({"history": [r.to_dict() for r in records]}), 200


@user_bp.get("/about")
def about_page():
    return render_template(
        "info_page.html",
        page_title="About MedFind",
        page_subtitle="Connecting patients and caregivers with verified local pharmacy stock.",
        page_sections=[
            {
                "heading": "Why We Built MedFind",
                "body": (
                    "Patients and caregivers often travel from store to store searching for urgent or "
                    "everyday medicines simply because there is no unified local visibility into what "
                    "nearby pharmacies currently carry. MedFind bridges that gap by letting registered "
                    "medical stores publish their medicine availability and prices directly from their "
                    "inventory console."
                ),
            },
            {
                "heading": "Pharmacy-Reported Transparency",
                "body": (
                    "MedFind only displays stock records submitted by administrator-approved pharmacies "
                    "and timestamps every update. When stock information becomes stale, it is marked "
                    "as 'Availability Not Confirmed' so users are never misled by outdated data."
                ),
            },
        ],
    )


@user_bp.get("/contact")
def contact_page():
    return render_template(
        "info_page.html",
        page_title="Contact MedFind",
        page_subtitle="Reach our platform support and pharmacy onboarding team.",
        page_sections=[
            {
                "heading": "Platform Support Desk (Demonstration)",
                "body": (
                    "Email: support@medfind.demo | Phone: +91 80 4000 9000 (Mon-Sat, 9:00 AM - 7:00 PM IST). "
                    "Office: MedFind Healthcare Informatics Lab, MG Road, Bengaluru 560001."
                ),
            },
            {
                "heading": "Pharmacy Onboarding Inquiries",
                "body": (
                    "Licensed retail pharmacies can apply directly through the Pharmacy Registration portal. "
                    "All applications undergo drug license verification by a MedFind administrator prior to activation."
                ),
            },
        ],
    )


@user_bp.get("/privacy")
def privacy_page():
    return render_template(
        "info_page.html",
        page_title="Privacy Policy",
        page_subtitle="How MedFind handles account data, location coordinates, and search history.",
        page_sections=[
            {
                "heading": "Data Collection & Purpose",
                "body": (
                    "We store only the account details needed for authentication and location-based pharmacy "
                    "matching (name, email, phone, address, city, PIN code). Passwords are encrypted using "
                    "Werkzeug PBKDF2-SHA256 hashing and are never stored in plain text."
                ),
            },
            {
                "heading": "Location Permission",
                "body": (
                    "Browser Geolocation is requested strictly with your explicit consent solely to calculate "
                    "distances to registered pharmacies. You may deny permission and enter a city, locality, "
                    "or PIN code manually at any time."
                ),
            },
        ],
    )


@user_bp.get("/terms")
def terms_page():
    return render_template(
        "info_page.html",
        page_title="Terms & Conditions",
        page_subtitle="Guidelines for customers and registered pharmacy partners using MedFind.",
        page_sections=[
            {
                "heading": "Informational Stock Platform",
                "body": (
                    "MedFind is an availability discovery platform and does not sell, prescribe, or dispense "
                    "medicines directly. Always contact the pharmacy before traveling to confirm current "
                    "shelf stock and prescription requirements."
                ),
            },
            {
                "heading": "Pharmacy Responsibilities",
                "body": (
                    "Registered pharmacies are solely responsible for maintaining accurate drug license details, "
                    "keeping stock quantities and prices current, and complying with applicable dispensing laws."
                ),
            },
        ],
    )


@user_bp.get("/disclaimer")
def disclaimer_page():
    return render_template(
        "info_page.html",
        page_title="Important Medical Disclaimer",
        page_subtitle="Please read carefully before using medicine information on MedFind.",
        page_sections=[
            {
                "heading": "No Medical Advice, Diagnosis, or Prescriptions",
                "body": (
                    "MedFind does not provide medical advice, diagnosis, clinical guidance, dosage instructions, "
                    "or treatment recommendations. Medicine names, brands, categories, and short descriptions "
                    "are displayed strictly for catalog identification and stock lookup."
                ),
            },
            {
                "heading": "Consult a Qualified Healthcare Professional",
                "body": (
                    "Always consult a licensed physician or pharmacist regarding medical conditions, drug "
                    "interactions, or prescription medicines. In a medical emergency, contact emergency services "
                    "or visit the nearest hospital immediately."
                ),
            },
        ],
    )
