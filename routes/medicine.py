"""Medicine search, catalog listing, and medicine detail endpoints."""

from __future__ import annotations

from flask import Blueprint, current_app, jsonify, render_template, request
from sqlalchemy import func, or_

from database.db import db_session
from models.inventory import PharmacyInventory
from models.medicine import Medicine, SearchHistory
from models.pharmacy import Pharmacy
from routes.security import clean_str, get_current_user

medicine_bp = Blueprint("medicine", __name__)


@medicine_bp.get("/medicines")
def medicine_search_page():
    initial_query = clean_str(request.args.get("q"), 120)
    initial_location = clean_str(request.args.get("location"), 120)
    categories = [
        row[0]
        for row in db_session.query(Medicine.category)
        .distinct()
        .order_by(Medicine.category.asc())
        .all()
    ]
    return render_template(
        "medicine_search.html",
        initial_query=initial_query,
        initial_location=initial_location,
        categories=categories,
    )


@medicine_bp.get("/api/medicines")
def api_list_medicines():
    category = clean_str(request.args.get("category"), 100)
    q = clean_str(request.args.get("q"), 120)

    query = db_session.query(Medicine)
    if category:
        query = query.filter(func.lower(Medicine.category) == category.lower())
    if q:
        pattern = f"%{q.lower()}%"
        query = query.filter(
            or_(
                func.lower(Medicine.medicine_name).like(pattern),
                func.lower(Medicine.brand_name).like(pattern),
                func.lower(func.coalesce(Medicine.generic_name, "")).like(pattern),
                func.lower(Medicine.category).like(pattern),
            )
        )

    medicines = query.order_by(Medicine.medicine_name.asc()).all()
    categories = [
        row[0]
        for row in db_session.query(Medicine.category)
        .distinct()
        .order_by(Medicine.category.asc())
        .all()
    ]
    return (
        jsonify(
            {
                "medicines": [m.to_dict() for m in medicines],
                "total": len(medicines),
                "categories": categories,
            }
        ),
        200,
    )


@medicine_bp.get("/api/medicines/search")
def api_search_medicines():
    q = clean_str(request.args.get("q"), 120)
    category = clean_str(request.args.get("category"), 100)
    autocomplete = request.args.get("autocomplete", "0") == "1"
    log_search = request.args.get("log", "0") == "1"

    if not q and not category:
        if autocomplete:
            popular = (
                db_session.query(Medicine)
                .order_by(Medicine.id.asc())
                .limit(6)
                .all()
            )
            return jsonify({"medicines": [m.to_dict() for m in popular], "query": ""}), 200
        return jsonify({"error": "Please enter a medicine name, brand, generic name, or category to search."}), 400

    query = db_session.query(Medicine)
    if category:
        query = query.filter(func.lower(Medicine.category) == category.lower())
    if q:
        pattern = f"%{q.lower()}%"
        query = query.filter(
            or_(
                func.lower(Medicine.medicine_name).like(pattern),
                func.lower(Medicine.brand_name).like(pattern),
                func.lower(func.coalesce(Medicine.generic_name, "")).like(pattern),
                func.lower(Medicine.category).like(pattern),
            )
        )

    limit = 8 if autocomplete else 50
    matches = query.order_by(Medicine.medicine_name.asc()).limit(limit).all()

    stale_days = current_app.config.get("STOCK_STALE_DAYS", 7)
    results = []
    for med in matches:
        med_dict = med.to_dict()
        approved_items = (
            db_session.query(PharmacyInventory)
            .join(Pharmacy, Pharmacy.id == PharmacyInventory.pharmacy_id)
            .filter(
                PharmacyInventory.medicine_id == med.id,
                Pharmacy.approval_status == "approved",
            )
            .all()
        )
        available_count = 0
        prices = []
        for item in approved_items:
            eff_status, _ = item.effective_status(stale_days=stale_days)
            if eff_status in ("In Stock", "Low Stock"):
                available_count += 1
            if item.price is not None:
                prices.append(float(item.price))

        med_dict["pharmacy_count"] = len(approved_items)
        med_dict["available_pharmacy_count"] = available_count
        med_dict["min_price"] = min(prices) if prices else None
        med_dict["max_price"] = max(prices) if prices else None
        results.append(med_dict)

    user = get_current_user()
    if user and log_search and q:
        top_med_id = matches[0].id if matches else None
        db_session.add(
            SearchHistory(
                user_id=user.id,
                medicine_id=top_med_id,
                search_query=q,
            )
        )
        db_session.commit()

    return (
        jsonify(
            {
                "query": q,
                "count": len(results),
                "medicines": results,
            }
        ),
        200,
    )


@medicine_bp.get("/api/medicines/<int:medicine_id>")
def api_medicine_detail(medicine_id: int):
    med = db_session.get(Medicine, medicine_id)
    if not med:
        return jsonify({"error": "Medicine not found."}), 404

    stale_days = current_app.config.get("STOCK_STALE_DAYS", 7)
    items = (
        db_session.query(PharmacyInventory)
        .join(Pharmacy, Pharmacy.id == PharmacyInventory.pharmacy_id)
        .filter(
            PharmacyInventory.medicine_id == med.id,
            Pharmacy.approval_status == "approved",
        )
        .all()
    )
    return (
        jsonify(
            {
                "medicine": med.to_dict(),
                "inventory": [i.to_dict(stale_days=stale_days) for i in items],
                "confirmation_notice": "Please contact the pharmacy to confirm availability before visiting.",
            }
        ),
        200,
    )
