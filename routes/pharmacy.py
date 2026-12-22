"""Nearby pharmacy finder, pharmacy details, and pharmacy owner portal routes."""

from __future__ import annotations

from decimal import Decimal

from flask import Blueprint, current_app, jsonify, render_template, request
from sqlalchemy import func, or_

from database.db import db_session
from models.inventory import PharmacyInventory
from models.pharmacy import Pharmacy, PharmacyApprovalLog, resolve_manual_location_coords
from routes.security import (
    clean_str,
    get_current_user,
    is_valid_phone,
    is_valid_pincode,
    parse_optional_float,
    role_required,
)

pharmacy_bp = Blueprint("pharmacy", __name__)


@pharmacy_bp.get("/pharmacies")
def pharmacies_finder_page():
    initial_location = clean_str(request.args.get("location"), 120)
    selected_id = request.args.get("id", type=int)
    return render_template(
        "pharmacy_details.html",
        initial_location=initial_location,
        selected_pharmacy_id=selected_id,
    )


@pharmacy_bp.get("/pharmacy/<int:pharmacy_id>")
def pharmacy_detail_page(pharmacy_id: int):
    pharm = db_session.get(Pharmacy, pharmacy_id)
    user = get_current_user()
    if not pharm or (
        pharm.approval_status != "approved"
        and not (user and (user.role == "admin" or user.id == pharm.owner_user_id))
    ):
        return (
            render_template(
                "info_page.html",
                page_title="Pharmacy Not Found",
                page_subtitle="This pharmacy record does not exist or is awaiting approval.",
                page_body="Only administrator-approved pharmacies are listed publicly on MedFind.",
            ),
            404,
        )
    return render_template(
        "pharmacy_details.html",
        initial_location="",
        selected_pharmacy_id=pharmacy_id,
    )


@pharmacy_bp.get("/pharmacy/dashboard")
@role_required("pharmacy")
def pharmacy_dashboard_page():
    return render_template("pharmacy_dashboard.html")


@pharmacy_bp.get("/api/pharmacies")
def api_list_pharmacies():
    q = clean_str(request.args.get("q"), 120)
    city = clean_str(request.args.get("city"), 100)
    pincode = clean_str(request.args.get("pincode"), 12)

    query = db_session.query(Pharmacy).filter(Pharmacy.approval_status == "approved")
    if q:
        pattern = f"%{q.lower()}%"
        query = query.filter(
            or_(
                func.lower(Pharmacy.pharmacy_name).like(pattern),
                func.lower(Pharmacy.address).like(pattern),
                func.lower(Pharmacy.city).like(pattern),
                func.lower(Pharmacy.pincode).like(pattern),
            )
        )
    if city:
        query = query.filter(func.lower(Pharmacy.city) == city.lower())
    if pincode:
        query = query.filter(func.lower(Pharmacy.pincode) == pincode.lower())

    pharmacies = query.order_by(Pharmacy.pharmacy_name.asc()).all()
    return (
        jsonify(
            {
                "pharmacies": [p.to_dict() for p in pharmacies],
                "count": len(pharmacies),
            }
        ),
        200,
    )


@pharmacy_bp.get("/api/pharmacies/nearby")
def api_nearby_pharmacies():
    lat, lat_ok = parse_optional_float(request.args.get("lat"))
    lng, lng_ok = parse_optional_float(request.args.get("lng"))
    radius_km, rad_ok = parse_optional_float(request.args.get("radius"))
    location_text = clean_str(request.args.get("location"), 120)
    q = clean_str(request.args.get("q"), 120)

    if not lat_ok or not lng_ok or not rad_ok:
        return jsonify({"error": "Invalid geographic coordinate or radius parameter."}), 400

    resolved_label = None
    if (lat is None or lng is None) and location_text:
        resolved = resolve_manual_location_coords(location_text)
        if resolved:
            lat, lng, resolved_label = resolved

    query = db_session.query(Pharmacy).filter(Pharmacy.approval_status == "approved")
    if q:
        pattern = f"%{q.lower()}%"
        query = query.filter(
            or_(
                func.lower(Pharmacy.pharmacy_name).like(pattern),
                func.lower(Pharmacy.address).like(pattern),
            )
        )

    pharmacies = query.all()
    stale_days = current_app.config.get("STOCK_STALE_DAYS", 7)

    # If user gave a manual location that wasn't in our known coordinates table,
    # filter directly by city/address/pincode match.
    if location_text and lat is None and lng is None:
        loc_low = location_text.lower()
        filtered = [
            p
            for p in pharmacies
            if loc_low in p.city.lower()
            or loc_low in p.address.lower()
            or loc_low in p.pincode.lower()
        ]
        pharmacies = filtered

    results = []
    for p in pharmacies:
        p_dict = p.to_dict(user_lat=lat, user_lng=lng)
        if radius_km is not None and p_dict["distance_km"] is not None:
            if p_dict["distance_km"] > radius_km:
                continue

        stocked_items = (
            db_session.query(PharmacyInventory)
            .filter(PharmacyInventory.pharmacy_id == p.id)
            .all()
        )
        available_cnt = sum(
            1
            for item in stocked_items
            if item.effective_status(stale_days)[0] in ("In Stock", "Low Stock")
        )
        p_dict["stocked_medicine_count"] = len(stocked_items)
        p_dict["available_medicine_count"] = available_cnt
        results.append(p_dict)

    results.sort(
        key=lambda item: (
            item["distance_km"] is None,
            item["distance_km"] if item["distance_km"] is not None else 99999,
            item["pharmacy_name"].lower(),
        )
    )

    return (
        jsonify(
            {
                "pharmacies": results,
                "count": len(results),
                "center": (
                    {"lat": lat, "lng": lng, "label": resolved_label or location_text or "Your Location"}
                    if lat is not None and lng is not None
                    else None
                ),
                "location_query": location_text,
            }
        ),
        200,
    )


@pharmacy_bp.get("/api/pharmacies/<int:pharmacy_id>")
def api_pharmacy_detail(pharmacy_id: int):
    pharm = db_session.get(Pharmacy, pharmacy_id)
    if not pharm:
        return jsonify({"error": "Pharmacy not found."}), 404

    user = get_current_user()
    if pharm.approval_status != "approved" and not (
        user and (user.role == "admin" or user.id == pharm.owner_user_id)
    ):
        return jsonify({"error": "Pharmacy is not publicly available."}), 404

    lat, _ = parse_optional_float(request.args.get("lat"))
    lng, _ = parse_optional_float(request.args.get("lng"))
    stale_days = current_app.config.get("STOCK_STALE_DAYS", 7)

    items = (
        db_session.query(PharmacyInventory)
        .filter(PharmacyInventory.pharmacy_id == pharm.id)
        .order_by(PharmacyInventory.last_updated.desc())
        .all()
    )
    return (
        jsonify(
            {
                "pharmacy": pharm.to_dict(user_lat=lat, user_lng=lng),
                "inventory": [i.to_dict(stale_days=stale_days) for i in items],
                "confirmation_notice": "Please contact the pharmacy to confirm availability before visiting.",
            }
        ),
        200,
    )


@pharmacy_bp.get("/api/pharmacy/dashboard")
@role_required("pharmacy")
def api_pharmacy_dashboard():
    user = get_current_user()
    pharm = (
        db_session.query(Pharmacy)
        .filter(Pharmacy.owner_user_id == user.id)
        .first()
    )
    if not pharm:
        return jsonify({"error": "No pharmacy profile linked to this account."}), 404

    stale_days = current_app.config.get("STOCK_STALE_DAYS", 7)
    items = (
        db_session.query(PharmacyInventory)
        .filter(PharmacyInventory.pharmacy_id == pharm.id)
        .order_by(PharmacyInventory.last_updated.desc())
        .all()
    )
    serialized = [i.to_dict(stale_days=stale_days) for i in items]

    in_stock = sum(1 for i in serialized if i["availability_status"] == "In Stock")
    low_stock = sum(1 for i in serialized if i["availability_status"] == "Low Stock")
    out_of_stock = sum(1 for i in serialized if i["availability_status"] == "Out of Stock")
    unconfirmed = sum(
        1 for i in serialized if i["availability_status"] == "Availability Not Confirmed"
    )

    logs = (
        db_session.query(PharmacyApprovalLog)
        .filter(PharmacyApprovalLog.pharmacy_id == pharm.id)
        .order_by(PharmacyApprovalLog.created_at.desc())
        .limit(10)
        .all()
    )

    return (
        jsonify(
            {
                "pharmacy": pharm.to_dict(include_owner=True),
                "summary": {
                    "total_medicines": len(serialized),
                    "available_medicines": in_stock + low_stock,
                    "in_stock_medicines": in_stock,
                    "low_stock_medicines": low_stock,
                    "out_of_stock_medicines": out_of_stock,
                    "unconfirmed_medicines": unconfirmed,
                },
                "recent_updates": serialized[:6],
                "inventory": serialized,
                "approval_logs": [log.to_dict() for log in logs],
            }
        ),
        200,
    )


@pharmacy_bp.put("/api/pharmacy/profile")
@role_required("pharmacy")
def api_update_own_pharmacy():
    user = get_current_user()
    pharm = (
        db_session.query(Pharmacy)
        .filter(Pharmacy.owner_user_id == user.id)
        .first()
    )
    if not pharm:
        return jsonify({"error": "No pharmacy profile linked to this account."}), 404

    data = request.get_json(silent=True) or {}
    pharmacy_name = clean_str(data.get("pharmacy_name"), 160)
    phone = clean_str(data.get("phone"), 20)
    address = clean_str(data.get("address"), 255)
    city = clean_str(data.get("city"), 100)
    pincode = clean_str(data.get("pincode"), 12)
    lat, lat_ok = parse_optional_float(data.get("latitude"))
    lng, lng_ok = parse_optional_float(data.get("longitude"))

    if len(pharmacy_name) < 3:
        return jsonify({"error": "Pharmacy name must be at least 3 characters."}), 400
    if not is_valid_phone(phone):
        return jsonify({"error": "Please enter a valid pharmacy phone number."}), 400
    if len(address) < 4 or len(city) < 2 or not is_valid_pincode(pincode):
        return jsonify({"error": "Please enter a valid address, city, and PIN code."}), 400
    if not lat_ok or not lng_ok:
        return jsonify({"error": "Latitude and longitude must be valid numbers."}), 400
    if lat is not None and not (-90 <= lat <= 90):
        return jsonify({"error": "Latitude must be between -90 and 90."}), 400
    if lng is not None and not (-180 <= lng <= 180):
        return jsonify({"error": "Longitude must be between -180 and 180."}), 400

    pharm.pharmacy_name = pharmacy_name
    pharm.phone = phone
    pharm.address = address
    pharm.city = city
    pharm.pincode = pincode
    if lat is not None:
        pharm.latitude = Decimal(f"{lat:.6f}")
    if lng is not None:
        pharm.longitude = Decimal(f"{lng:.6f}")
    db_session.commit()

    return (
        jsonify(
            {
                "message": "Pharmacy details updated successfully.",
                "pharmacy": pharm.to_dict(),
            }
        ),
        200,
    )
