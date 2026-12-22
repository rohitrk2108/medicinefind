"""Administrator dashboard, user management, pharmacy approval/verification, and catalog CRUD routes."""

from __future__ import annotations

from decimal import Decimal

from flask import Blueprint, current_app, jsonify, render_template, request
from sqlalchemy import func, or_

from database.db import db_session
from models.inventory import PharmacyInventory
from models.medicine import Medicine
from models.pharmacy import Pharmacy, PharmacyApprovalLog
from models.user import User
from routes.security import (
    clean_str,
    get_current_user,
    is_valid_email,
    is_valid_phone,
    is_valid_pincode,
    parse_optional_float,
    role_required,
)

admin_bp = Blueprint("admin", __name__)


@admin_bp.get("/admin/dashboard")
@role_required("admin")
def admin_dashboard_page():
    return render_template("admin_dashboard.html")


@admin_bp.get("/api/admin/dashboard")
@role_required("admin")
def api_admin_dashboard():
    total_users = db_session.query(func.count(User.id)).scalar() or 0
    total_customers = (
        db_session.query(func.count(User.id)).filter(User.role == "customer").scalar() or 0
    )
    total_pharmacy_users = (
        db_session.query(func.count(User.id)).filter(User.role == "pharmacy").scalar() or 0
    )
    total_pharmacies = db_session.query(func.count(Pharmacy.id)).scalar() or 0
    approved_pharmacies = (
        db_session.query(func.count(Pharmacy.id))
        .filter(Pharmacy.approval_status == "approved")
        .scalar()
        or 0
    )
    pending_pharmacies = (
        db_session.query(func.count(Pharmacy.id))
        .filter(Pharmacy.approval_status == "pending")
        .scalar()
        or 0
    )
    rejected_pharmacies = (
        db_session.query(func.count(Pharmacy.id))
        .filter(Pharmacy.approval_status == "rejected")
        .scalar()
        or 0
    )
    total_medicines = db_session.query(func.count(Medicine.id)).scalar() or 0
    total_stock_records = db_session.query(func.count(PharmacyInventory.id)).scalar() or 0

    stale_days = current_app.config.get("STOCK_STALE_DAYS", 7)
    all_inventory = db_session.query(PharmacyInventory).all()
    status_counts = {
        "In Stock": 0,
        "Low Stock": 0,
        "Out of Stock": 0,
        "Availability Not Confirmed": 0,
    }
    for inv in all_inventory:
        eff_status, _ = inv.effective_status(stale_days=stale_days)
        status_counts[eff_status] = status_counts.get(eff_status, 0) + 1

    category_rows = (
        db_session.query(Medicine.category, func.count(Medicine.id))
        .group_by(Medicine.category)
        .order_by(func.count(Medicine.id).desc())
        .all()
    )
    recent_logs = (
        db_session.query(PharmacyApprovalLog)
        .order_by(PharmacyApprovalLog.created_at.desc())
        .limit(12)
        .all()
    )

    return (
        jsonify(
            {
                "analytics": {
                    "total_users": int(total_users),
                    "total_customers": int(total_customers),
                    "total_pharmacy_users": int(total_pharmacy_users),
                    "total_pharmacies": int(total_pharmacies),
                    "approved_pharmacies": int(approved_pharmacies),
                    "pending_pharmacies": int(pending_pharmacies),
                    "rejected_pharmacies": int(rejected_pharmacies),
                    "total_medicines": int(total_medicines),
                    "total_stock_records": int(total_stock_records),
                },
                "charts": {
                    "inventory_status": status_counts,
                    "pharmacy_status": {
                        "Approved": int(approved_pharmacies),
                        "Pending": int(pending_pharmacies),
                        "Rejected": int(rejected_pharmacies),
                    },
                    "medicine_categories": [
                        {"category": row[0], "count": int(row[1])}
                        for row in category_rows
                    ],
                },
                "approval_logs": [log.to_dict() for log in recent_logs],
            }
        ),
        200,
    )


@admin_bp.get("/api/admin/users")
@role_required("admin")
def api_admin_list_users():
    role = clean_str(request.args.get("role"), 20).lower()
    q = clean_str(request.args.get("q"), 120)

    query = db_session.query(User)
    if role in ("customer", "pharmacy", "admin"):
        query = query.filter(User.role == role)
    if q:
        pattern = f"%{q.lower()}%"
        query = query.filter(
            or_(
                func.lower(User.full_name).like(pattern),
                func.lower(User.email).like(pattern),
                func.lower(User.city).like(pattern),
            )
        )

    users = query.order_by(User.created_at.desc()).all()
    return jsonify({"users": [u.to_dict() for u in users]}), 200


@admin_bp.put("/api/admin/users/<int:user_id>/status")
@role_required("admin")
def api_admin_toggle_user_status(user_id: int):
    current_admin = get_current_user()
    if user_id == current_admin.id:
        return jsonify({"error": "You cannot deactivate your own administrator account."}), 400

    target = db_session.get(User, user_id)
    if not target:
        return jsonify({"error": "User not found."}), 404

    data = request.get_json(silent=True) or {}
    if "is_active" not in data:
        target.is_active = not bool(target.is_active)
    else:
        target.is_active = bool(data.get("is_active"))

    db_session.commit()
    state_label = "activated" if target.is_active else "deactivated"
    return (
        jsonify(
            {
                "message": f"Account {target.email} {state_label}.",
                "user": target.to_dict(),
            }
        ),
        200,
    )


@admin_bp.get("/api/admin/pharmacies")
@role_required("admin")
def api_admin_list_pharmacies():
    status = clean_str(request.args.get("status"), 20).lower()
    query = db_session.query(Pharmacy)
    if status in ("pending", "approved", "rejected"):
        query = query.filter(Pharmacy.approval_status == status)
    pharmacies = query.order_by(Pharmacy.created_at.desc()).all()
    return (
        jsonify(
            {
                "pharmacies": [p.to_dict(include_owner=True) for p in pharmacies],
            }
        ),
        200,
    )


@admin_bp.put("/api/admin/pharmacies/<int:pharmacy_id>/approve")
@role_required("admin")
def api_admin_approve_pharmacy(pharmacy_id: int):
    admin_user = get_current_user()
    pharm = db_session.get(Pharmacy, pharmacy_id)
    if not pharm:
        return jsonify({"error": "Pharmacy not found."}), 404

    data = request.get_json(silent=True) or {}
    action = clean_str(data.get("action") or data.get("status") or "approved", 20).lower()
    if action in ("approve", "approved"):
        action = "approved"
    elif action in ("reject", "rejected"):
        action = "rejected"
    else:
        return jsonify({"error": "Invalid action. Use 'approved' or 'rejected'."}), 400

    remarks = clean_str(data.get("remarks"), 500) or (
        f"Pharmacy {action} by administrator {admin_user.full_name}."
    )

    pharm.approval_status = action
    if action == "approved":
        pharm.is_verified = bool(data.get("is_verified", True))
    else:
        pharm.is_verified = False

    log = PharmacyApprovalLog(
        pharmacy_id=pharm.id,
        admin_id=admin_user.id,
        action=action,
        remarks=remarks,
    )
    db_session.add(log)
    db_session.commit()

    return (
        jsonify(
            {
                "message": f"{pharm.pharmacy_name} marked as {action}.",
                "pharmacy": pharm.to_dict(include_owner=True),
                "log": log.to_dict(),
            }
        ),
        200,
    )


@admin_bp.put("/api/admin/pharmacies/<int:pharmacy_id>")
@role_required("admin")
def api_admin_edit_pharmacy(pharmacy_id: int):
    admin_user = get_current_user()
    pharm = db_session.get(Pharmacy, pharmacy_id)
    if not pharm:
        return jsonify({"error": "Pharmacy not found."}), 404

    data = request.get_json(silent=True) or {}
    pharmacy_name = clean_str(data.get("pharmacy_name") or pharm.pharmacy_name, 160)
    phone = clean_str(data.get("phone") or pharm.phone, 20)
    email = clean_str(data.get("email") or pharm.email, 190).lower()
    address = clean_str(data.get("address") or pharm.address, 255)
    city = clean_str(data.get("city") or pharm.city, 100)
    pincode = clean_str(data.get("pincode") or pharm.pincode, 12)
    reg_no = clean_str(data.get("registration_number") or pharm.registration_number, 80)

    if len(pharmacy_name) < 3 or not is_valid_phone(phone) or not is_valid_email(email):
        return jsonify({"error": "Invalid pharmacy name, phone, or email."}), 400
    if len(address) < 4 or len(city) < 2 or not is_valid_pincode(pincode):
        return jsonify({"error": "Invalid address, city, or PIN code."}), 400

    lat, lat_ok = parse_optional_float(data.get("latitude", pharm.latitude))
    lng, lng_ok = parse_optional_float(data.get("longitude", pharm.longitude))
    if not lat_ok or not lng_ok:
        return jsonify({"error": "Invalid coordinates."}), 400

    duplicate_reg = (
        db_session.query(Pharmacy)
        .filter(
            func.lower(Pharmacy.registration_number) == reg_no.lower(),
            Pharmacy.id != pharm.id,
        )
        .first()
    )
    if duplicate_reg:
        return jsonify({"error": "Another pharmacy already uses that registration number."}), 409

    was_verified = bool(pharm.is_verified)
    pharm.pharmacy_name = pharmacy_name
    pharm.phone = phone
    pharm.email = email
    pharm.address = address
    pharm.city = city
    pharm.pincode = pincode
    pharm.registration_number = reg_no
    if lat is not None:
        pharm.latitude = Decimal(f"{lat:.6f}")
    if lng is not None:
        pharm.longitude = Decimal(f"{lng:.6f}")
    if "is_verified" in data:
        pharm.is_verified = bool(data.get("is_verified"))

    action = "verified" if (not was_verified and pharm.is_verified) else "updated"
    log = PharmacyApprovalLog(
        pharmacy_id=pharm.id,
        admin_id=admin_user.id,
        action=action,
        remarks=clean_str(data.get("remarks"), 300) or f"Pharmacy record {action} by admin.",
    )
    db_session.add(log)
    db_session.commit()

    return (
        jsonify(
            {
                "message": "Pharmacy details updated successfully.",
                "pharmacy": pharm.to_dict(include_owner=True),
            }
        ),
        200,
    )


@admin_bp.get("/api/admin/medicines")
@role_required("admin")
def api_admin_list_medicines():
    meds = db_session.query(Medicine).order_by(Medicine.medicine_name.asc()).all()
    results = []
    for med in meds:
        d = med.to_dict()
        d["inventory_count"] = (
            db_session.query(func.count(PharmacyInventory.id))
            .filter(PharmacyInventory.medicine_id == med.id)
            .scalar()
            or 0
        )
        results.append(d)
    return jsonify({"medicines": results}), 200


@admin_bp.post("/api/admin/medicines")
@role_required("admin")
def api_admin_add_medicine():
    data = request.get_json(silent=True) or {}
    med_name = clean_str(data.get("medicine_name"), 160)
    brand_name = clean_str(data.get("brand_name"), 160)
    generic_name = clean_str(data.get("generic_name"), 160) or None
    category = clean_str(data.get("category"), 100)
    description = clean_str(data.get("description"), 1000)

    if len(med_name) < 2 or len(brand_name) < 2 or len(category) < 2 or len(description) < 5:
        return (
            jsonify(
                {
                    "error": "Medicine name, brand name, category, and description are all required."
                }
            ),
            400,
        )

    med = Medicine(
        medicine_name=med_name,
        brand_name=brand_name,
        generic_name=generic_name,
        category=category,
        description=description,
    )
    db_session.add(med)
    db_session.commit()
    return jsonify({"message": "Medicine added to catalog.", "medicine": med.to_dict()}), 201


@admin_bp.put("/api/admin/medicines/<int:medicine_id>")
@role_required("admin")
def api_admin_edit_medicine(medicine_id: int):
    med = db_session.get(Medicine, medicine_id)
    if not med:
        return jsonify({"error": "Medicine not found."}), 404

    data = request.get_json(silent=True) or {}
    med_name = clean_str(data.get("medicine_name"), 160)
    brand_name = clean_str(data.get("brand_name"), 160)
    generic_name = clean_str(data.get("generic_name"), 160) or None
    category = clean_str(data.get("category"), 100)
    description = clean_str(data.get("description"), 1000)

    if len(med_name) < 2 or len(brand_name) < 2 or len(category) < 2 or len(description) < 5:
        return jsonify({"error": "Please provide valid medicine details."}), 400

    med.medicine_name = med_name
    med.brand_name = brand_name
    med.generic_name = generic_name
    med.category = category
    med.description = description
    db_session.commit()
    return jsonify({"message": "Medicine updated successfully.", "medicine": med.to_dict()}), 200


@admin_bp.delete("/api/admin/medicines/<int:medicine_id>")
@role_required("admin")
def api_admin_delete_medicine(medicine_id: int):
    med = db_session.get(Medicine, medicine_id)
    if not med:
        return jsonify({"error": "Medicine not found."}), 404

    db_session.delete(med)
    db_session.commit()
    return jsonify({"message": "Medicine deleted from catalog."}), 200


@admin_bp.get("/api/admin/inventory")
@role_required("admin")
def api_admin_inventory():
    stale_days = current_app.config.get("STOCK_STALE_DAYS", 7)
    items = (
        db_session.query(PharmacyInventory)
        .order_by(PharmacyInventory.last_updated.desc())
        .all()
    )
    return (
        jsonify({"inventory": [i.to_dict(stale_days=stale_days) for i in items]}),
        200,
    )
