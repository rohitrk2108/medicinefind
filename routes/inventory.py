"""Inventory search (with filtering/sorting) and pharmacy-owned stock CRUD endpoints."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

from flask import Blueprint, current_app, jsonify, request
from sqlalchemy import func, or_

from database.db import db_session
from models.inventory import (
    AVAILABILITY_RANK,
    PharmacyInventory,
    compute_availability_status,
)
from models.medicine import Medicine, SearchHistory
from models.pharmacy import Pharmacy, resolve_manual_location_coords
from routes.security import (
    clean_str,
    get_current_user,
    parse_int,
    parse_optional_float,
    role_required,
)

inventory_bp = Blueprint("inventory", __name__)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


@inventory_bp.get("/api/inventory/search")
def api_inventory_search():
    q = clean_str(request.args.get("q"), 120)
    medicine_id_param, med_id_ok = parse_optional_float(request.args.get("medicine_id"))
    medicine_id = int(medicine_id_param) if medicine_id_param is not None else None
    lat, lat_ok = parse_optional_float(request.args.get("lat"))
    lng, lng_ok = parse_optional_float(request.args.get("lng"))
    location_text = clean_str(request.args.get("location"), 120)
    max_distance, dist_ok = parse_optional_float(request.args.get("max_distance"))
    availability_filter = clean_str(request.args.get("availability"), 40)
    max_price, price_ok = parse_optional_float(request.args.get("max_price"))
    pharmacy_name_filter = clean_str(request.args.get("pharmacy_name"), 120).lower()
    sort_by = clean_str(request.args.get("sort_by"), 24).lower() or "nearest"
    record_history = request.args.get("record_history", "0") == "1"

    if not med_id_ok or not lat_ok or not lng_ok or not dist_ok or not price_ok:
        return jsonify({"error": "Invalid numeric search filter parameter."}), 400

    if not q and medicine_id is None:
        return jsonify({"error": "Please enter a medicine name, brand, generic name, or category."}), 400

    resolved_location_label = None
    if (lat is None or lng is None) and location_text:
        resolved = resolve_manual_location_coords(location_text)
        if resolved:
            lat, lng, resolved_location_label = resolved

    # 1. Find matching medicines in catalog
    med_query = db_session.query(Medicine)
    if medicine_id is not None:
        med_query = med_query.filter(Medicine.id == medicine_id)
    if q:
        pattern = f"%{q.lower()}%"
        med_query = med_query.filter(
            or_(
                func.lower(Medicine.medicine_name).like(pattern),
                func.lower(Medicine.brand_name).like(pattern),
                func.lower(func.coalesce(Medicine.generic_name, "")).like(pattern),
                func.lower(Medicine.category).like(pattern),
            )
        )
    matched_medicines = med_query.order_by(Medicine.medicine_name.asc()).all()
    matched_med_ids = [m.id for m in matched_medicines]

    # Record search history for logged-in customer/user
    user = get_current_user()
    if user and record_history and (q or medicine_id):
        db_session.add(
            SearchHistory(
                user_id=user.id,
                medicine_id=matched_med_ids[0] if matched_med_ids else None,
                search_query=q or (matched_medicines[0].medicine_name if matched_medicines else ""),
            )
        )
        db_session.commit()

    if not matched_med_ids:
        return (
            jsonify(
                {
                    "query": q,
                    "medicines": [],
                    "results": [],
                    "total_results": 0,
                    "resolved_location": (
                        {"lat": lat, "lng": lng, "label": resolved_location_label or location_text}
                        if lat is not None and lng is not None
                        else None
                    ),
                    "confirmation_notice": "Please contact the pharmacy to confirm availability before visiting.",
                }
            ),
            200,
        )

    # 2. Retrieve approved pharmacy stock records matching those medicines
    stale_days = current_app.config.get("STOCK_STALE_DAYS", 7)
    inv_rows = (
        db_session.query(PharmacyInventory)
        .join(Pharmacy, Pharmacy.id == PharmacyInventory.pharmacy_id)
        .filter(
            PharmacyInventory.medicine_id.in_(matched_med_ids),
            Pharmacy.approval_status == "approved",
        )
        .all()
    )

    filtered_results = []
    for row in inv_rows:
        item = row.to_dict(user_lat=lat, user_lng=lng, stale_days=stale_days)
        pharm = item["pharmacy"]
        if not pharm:
            continue

        # Manual location text fallback if coordinates were unknown
        if location_text and lat is None and lng is None:
            loc_low = location_text.lower()
            if (
                loc_low not in pharm["city"].lower()
                and loc_low not in pharm["address"].lower()
                and loc_low not in pharm["pincode"].lower()
            ):
                continue

        if pharmacy_name_filter and pharmacy_name_filter not in pharm["pharmacy_name"].lower():
            continue

        if max_distance is not None and pharm["distance_km"] is not None:
            if pharm["distance_km"] > max_distance:
                continue

        if max_price is not None and item["price"] is not None:
            if item["price"] > max_price:
                continue
        elif max_price is not None and item["price"] is None:
            continue

        if availability_filter and availability_filter.lower() != "all":
            if availability_filter.lower() == "available_only":
                if item["availability_status"] not in ("In Stock", "Low Stock"):
                    continue
            elif item["availability_status"].lower() != availability_filter.lower():
                continue

        filtered_results.append(item)

    # 3. Sort results: nearest, availability, price
    def sort_key(entry: dict):
        dist = entry["pharmacy"]["distance_km"]
        dist_val = dist if dist is not None else 99999.0
        avail_val = AVAILABILITY_RANK.get(entry["availability_status"], 9)
        price_val = entry["price"] if entry["price"] is not None else 999999.0
        if sort_by == "price":
            return (entry["price"] is None, price_val, avail_val, dist is None, dist_val)
        if sort_by == "availability":
            return (avail_val, dist is None, dist_val, entry["price"] is None, price_val)
        # Default: nearest
        return (dist is None, dist_val, avail_val, entry["price"] is None, price_val)

    filtered_results.sort(key=sort_key)

    return (
        jsonify(
            {
                "query": q,
                "medicines": [m.to_dict() for m in matched_medicines],
                "results": filtered_results,
                "total_results": len(filtered_results),
                "resolved_location": (
                    {"lat": lat, "lng": lng, "label": resolved_location_label or location_text}
                    if lat is not None and lng is not None
                    else None
                ),
                "confirmation_notice": "Please contact the pharmacy to confirm availability before visiting.",
            }
        ),
        200,
    )


def _get_owned_pharmacy(user_id: int) -> Pharmacy | None:
    return (
        db_session.query(Pharmacy)
        .filter(Pharmacy.owner_user_id == user_id)
        .first()
    )


@inventory_bp.post("/api/inventory")
@role_required("pharmacy")
def api_add_inventory():
    user = get_current_user()
    pharm = _get_owned_pharmacy(user.id)
    if not pharm:
        return jsonify({"error": "No pharmacy profile linked to your account."}), 404
    if pharm.approval_status != "approved":
        return (
            jsonify(
                {
                    "error": (
                        f"Your pharmacy status is '{pharm.approval_status}'. "
                        "Inventory can only be managed after administrator approval."
                    )
                }
            ),
            403,
        )

    data = request.get_json(silent=True) or {}
    medicine_id, med_ok = parse_int(data.get("medicine_id")) if data.get("medicine_id") not in (None, "") else (None, True)
    if not med_ok:
        return jsonify({"error": "Invalid medicine ID."}), 400

    quantity, qty_ok = parse_int(data.get("quantity"))
    if not qty_ok or quantity is None or quantity < 0 or quantity > 1000000:
        return jsonify({"error": "Quantity must be a valid non-negative integer."}), 400

    raw_price = data.get("price")
    price_decimal = None
    if raw_price is not None and str(raw_price).strip() != "":
        try:
            price_decimal = Decimal(str(raw_price).strip())
            if price_decimal < 0 or price_decimal > Decimal("999999.99"):
                return jsonify({"error": "Price must be between 0 and 999999.99."}), 400
        except (InvalidOperation, ValueError):
            return jsonify({"error": "Price must be a valid decimal number."}), 400

    confirm_stock = data.get("confirm_stock", True)
    if isinstance(confirm_stock, str):
        confirm_stock = confirm_stock.lower() not in ("false", "0", "no")

    # Resolve or create medicine
    if medicine_id is not None:
        medicine = db_session.get(Medicine, medicine_id)
        if not medicine:
            return jsonify({"error": "Selected medicine not found in catalog."}), 404
    else:
        med_name = clean_str(data.get("medicine_name"), 160)
        brand_name = clean_str(data.get("brand_name"), 160)
        generic_name = clean_str(data.get("generic_name"), 160) or None
        category = clean_str(data.get("category"), 100) or "General"
        description = clean_str(data.get("description"), 1000) or (
            "Pharmacy-submitted medicine catalog entry for stock lookup."
        )
        if len(med_name) < 2 or len(brand_name) < 2:
            return (
                jsonify(
                    {
                        "error": "Please select an existing medicine or enter both Medicine Name and Brand Name."
                    }
                ),
                400,
            )
        medicine = (
            db_session.query(Medicine)
            .filter(
                func.lower(Medicine.medicine_name) == med_name.lower(),
                func.lower(Medicine.brand_name) == brand_name.lower(),
            )
            .first()
        )
        if not medicine:
            medicine = Medicine(
                medicine_name=med_name,
                brand_name=brand_name,
                generic_name=generic_name,
                category=category,
                description=description,
            )
            db_session.add(medicine)
            db_session.flush()

    duplicate = (
        db_session.query(PharmacyInventory)
        .filter(
            PharmacyInventory.pharmacy_id == pharm.id,
            PharmacyInventory.medicine_id == medicine.id,
        )
        .first()
    )
    if duplicate:
        return (
            jsonify(
                {
                    "error": "This medicine already exists in your inventory. Please update the existing record instead."
                }
            ),
            409,
        )

    now = _utcnow()
    stale_days = current_app.config.get("STOCK_STALE_DAYS", 7)
    status = compute_availability_status(
        quantity=quantity,
        last_updated=now,
        confirmed=bool(confirm_stock),
        stale_days=stale_days,
    )

    new_item = PharmacyInventory(
        pharmacy_id=pharm.id,
        medicine_id=medicine.id,
        quantity=quantity,
        price=price_decimal,
        last_updated=now,
        availability_status=status,
    )
    db_session.add(new_item)
    db_session.commit()

    return (
        jsonify(
            {
                "message": "Medicine added to pharmacy inventory.",
                "item": new_item.to_dict(stale_days=stale_days),
            }
        ),
        201,
    )


@inventory_bp.put("/api/inventory/<int:inventory_id>")
@role_required("pharmacy")
def api_update_inventory(inventory_id: int):
    user = get_current_user()
    pharm = _get_owned_pharmacy(user.id)
    if not pharm:
        return jsonify({"error": "No pharmacy profile linked to your account."}), 404
    if pharm.approval_status != "approved":
        return (
            jsonify(
                {
                    "error": "Inventory cannot be updated until your pharmacy is approved."
                }
            ),
            403,
        )

    item = db_session.get(PharmacyInventory, inventory_id)
    if not item:
        return jsonify({"error": "Inventory record not found."}), 404
    if item.pharmacy_id != pharm.id:
        return (
            jsonify(
                {
                    "error": "Access denied. You may only manage inventory for your own pharmacy."
                }
            ),
            403,
        )

    data = request.get_json(silent=True) or {}
    if "quantity" in data:
        quantity, qty_ok = parse_int(data.get("quantity"))
        if not qty_ok or quantity is None or quantity < 0 or quantity > 1000000:
            return jsonify({"error": "Quantity must be a valid non-negative integer."}), 400
        item.quantity = quantity

    if "price" in data:
        raw_price = data.get("price")
        if raw_price is None or str(raw_price).strip() == "":
            item.price = None
        else:
            try:
                price_decimal = Decimal(str(raw_price).strip())
                if price_decimal < 0 or price_decimal > Decimal("999999.99"):
                    return jsonify({"error": "Price must be between 0 and 999999.99."}), 400
                item.price = price_decimal
            except (InvalidOperation, ValueError):
                return jsonify({"error": "Price must be a valid decimal number."}), 400

    confirm_stock = data.get("confirm_stock", True)
    if isinstance(confirm_stock, str):
        confirm_stock = confirm_stock.lower() not in ("false", "0", "no")
    if data.get("availability_status") == "Availability Not Confirmed":
        confirm_stock = False

    now = _utcnow()
    stale_days = current_app.config.get("STOCK_STALE_DAYS", 7)
    item.last_updated = now
    item.availability_status = compute_availability_status(
        quantity=item.quantity,
        last_updated=now,
        confirmed=bool(confirm_stock),
        stale_days=stale_days,
    )
    db_session.commit()

    return (
        jsonify(
            {
                "message": "Inventory record updated successfully.",
                "item": item.to_dict(stale_days=stale_days),
            }
        ),
        200,
    )


@inventory_bp.delete("/api/inventory/<int:inventory_id>")
@role_required("pharmacy")
def api_delete_inventory(inventory_id: int):
    user = get_current_user()
    pharm = _get_owned_pharmacy(user.id)
    if not pharm:
        return jsonify({"error": "No pharmacy profile linked to your account."}), 404

    item = db_session.get(PharmacyInventory, inventory_id)
    if not item:
        return jsonify({"error": "Inventory record not found."}), 404
    if item.pharmacy_id != pharm.id:
        return (
            jsonify(
                {
                    "error": "Access denied. You may only delete inventory belonging to your own pharmacy."
                }
            ),
            403,
        )

    db_session.delete(item)
    db_session.commit()
    return jsonify({"message": "Inventory record deleted successfully."}), 200
