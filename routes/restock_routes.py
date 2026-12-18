"""REST API routes for store manager restock requests and vendor fulfillment."""

from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone

from flask import Blueprint, jsonify, request

from models.db import compute_stock_status, execute, query_all, query_one
from routes import current_user, login_required
from services.cache_service import cache_service
from services.sns_service import resolve_alerts_for_product

restock_bp = Blueprint("restock", __name__)


@restock_bp.get("/api/restock-requests")
@login_required(roles=["admin", "manager", "vendor"])
def list_restock_requests():
    user = current_user()
    base_sql = """
        SELECT rr.*, p.product_code, p.name AS product_name, p.stock_quantity AS current_stock,
               p.stock_status, p.image_url,
               req.full_name AS requested_by_name,
               vnd.full_name AS vendor_name,
               s.tracking_number, s.status AS shipment_status
        FROM restock_requests rr
        JOIN products p ON p.id = rr.product_id
        JOIN users req ON req.id = rr.requested_by
        LEFT JOIN users vnd ON vnd.id = rr.vendor_id
        LEFT JOIN shipments s ON s.restock_request_id = rr.id
    """
    if user["role"] == "vendor":
        rows = query_all(
            base_sql + " WHERE rr.vendor_id = ? OR rr.vendor_id IS NULL ORDER BY rr.id DESC",
            (user["id"],),
        )
    else:
        rows = query_all(base_sql + " ORDER BY rr.id DESC")

    for row in rows:
        row["created_at"] = str(row["created_at"])
        row["updated_at"] = str(row["updated_at"])
    return jsonify({"restock_requests": rows})


@restock_bp.post("/api/restock-requests")
@login_required(roles=["admin", "manager"])
def create_restock_request():
    user = current_user()
    data = request.get_json(silent=True) or {}
    try:
        product_id = int(data["product_id"])
        requested_qty = int(data["requested_quantity"])
    except (KeyError, TypeError, ValueError):
        return jsonify({"error": "Valid product_id and requested_quantity are required."}), 400

    if requested_qty <= 0:
        return jsonify({"error": "Requested quantity must be greater than zero."}), 400

    product = query_one("SELECT * FROM products WHERE id = ?", (product_id,))
    if not product:
        return jsonify({"error": "Product not found."}), 404

    vendor_id = product["vendor_id"]
    if not vendor_id:
        vendor = query_one("SELECT id FROM users WHERE role = 'vendor' ORDER BY id ASC LIMIT 1")
        vendor_id = vendor["id"] if vendor else None

    request_code = f"RST-{random.randint(500, 999)}"
    while query_one("SELECT id FROM restock_requests WHERE request_code = ?", (request_code,)):
        request_code = f"RST-{random.randint(500, 999)}"

    notes = str(data.get("notes", "")).strip() or f"Replenishment request for {product['name']}"

    req_id = execute(
        """
        INSERT INTO restock_requests (request_code, product_id, requested_by, vendor_id, requested_quantity, supplied_quantity, status, notes)
        VALUES (?, ?, ?, ?, ?, 0, 'Requested', ?)
        """,
        (request_code, product_id, user["id"], vendor_id, requested_qty, notes),
    )

    tracking_number = f"SL-IN-{random.randint(50000, 99999)}"
    eta = (datetime.now(timezone.utc) + timedelta(days=5)).strftime("%Y-%m-%d")
    execute(
        """
        INSERT INTO shipments (tracking_number, direction, restock_request_id, carrier, origin_location, destination_location, status, estimated_delivery)
        VALUES (?, 'incoming', ?, 'Atelier Freight Express', 'Partner Vendor Atelier', 'StyleLane Secaucus Warehouse', 'Preparing', ?)
        """,
        (tracking_number, req_id, eta),
    )

    cache_service.invalidate_prefix("analytics:")
    created = query_one("SELECT * FROM restock_requests WHERE id = ?", (req_id,))
    return jsonify({"restock_request": created, "tracking_number": tracking_number}), 201


@restock_bp.patch("/api/restock-requests/<int:request_id>")
@login_required(roles=["admin", "manager", "vendor"])
def update_restock_request(request_id: int):
    existing = query_one("SELECT * FROM restock_requests WHERE id = ?", (request_id,))
    if not existing:
        return jsonify({"error": "Restock request not found."}), 404

    data = request.get_json(silent=True) or {}
    new_status = str(data.get("status", existing["status"])).strip()
    allowed_statuses = {"Requested", "Approved", "Dispatched", "In Transit", "Delivered"}
    if new_status not in allowed_statuses:
        return jsonify({"error": f"Invalid status. Allowed: {', '.join(sorted(allowed_statuses))}."}), 400

    try:
        supplied_qty = int(data.get("supplied_quantity", existing["supplied_quantity"] or existing["requested_quantity"]))
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid supplied_quantity."}), 400

    if supplied_qty < 0:
        return jsonify({"error": "Supplied quantity cannot be negative."}), 400

    was_delivered = existing["status"] == "Delivered"

    execute(
        """
        UPDATE restock_requests
        SET status = ?, supplied_quantity = ?, updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
        """,
        (new_status, supplied_qty, request_id),
    )

    shipment_status = {
        "Requested": "Preparing",
        "Approved": "Preparing",
        "Dispatched": "Dispatched",
        "In Transit": "In Transit",
        "Delivered": "Delivered",
    }[new_status]
    execute(
        "UPDATE shipments SET status = ?, updated_at = CURRENT_TIMESTAMP WHERE restock_request_id = ?",
        (shipment_status, request_id),
    )

    # Automatically replenish product inventory once delivery completes
    if new_status == "Delivered" and not was_delivered:
        product = query_one("SELECT * FROM products WHERE id = ?", (existing["product_id"],))
        if product:
            added = supplied_qty if supplied_qty > 0 else int(existing["requested_quantity"])
            updated_qty = int(product["stock_quantity"]) + added
            updated_status = compute_stock_status(updated_qty, int(product["reorder_level"]))
            execute(
                "UPDATE products SET stock_quantity = ?, stock_status = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (updated_qty, updated_status, product["id"]),
            )
            if updated_qty > int(product["reorder_level"]):
                resolve_alerts_for_product(product["id"])

    cache_service.invalidate_prefix("products:")
    cache_service.invalidate_prefix("analytics:")

    updated = query_one("SELECT * FROM restock_requests WHERE id = ?", (request_id,))
    return jsonify({"restock_request": updated})
