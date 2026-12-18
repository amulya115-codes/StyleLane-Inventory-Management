"""REST API routes for customer orders, checkout, and shipment tracking."""

from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone

from flask import Blueprint, jsonify, request

from models.db import compute_stock_status, execute, query_all, query_one
from routes import current_user, login_required
from services.cache_service import cache_service
from services.sns_service import publish_stock_alert

order_bp = Blueprint("orders", __name__)


@order_bp.get("/api/orders")
@login_required(roles=["customer", "admin", "manager"])
def list_orders():
    user = current_user()
    if user["role"] == "customer":
        orders = query_all(
            """
            SELECT o.*, u.full_name AS customer_name, u.email AS customer_email,
                   s.tracking_number, s.status AS shipment_status, s.carrier, s.estimated_delivery
            FROM orders o
            JOIN users u ON u.id = o.customer_id
            LEFT JOIN shipments s ON s.order_id = o.id
            WHERE o.customer_id = ?
            ORDER BY o.id DESC
            """,
            (user["id"],),
        )
    else:
        orders = query_all(
            """
            SELECT o.*, u.full_name AS customer_name, u.email AS customer_email,
                   s.tracking_number, s.status AS shipment_status, s.carrier, s.estimated_delivery
            FROM orders o
            JOIN users u ON u.id = o.customer_id
            LEFT JOIN shipments s ON s.order_id = o.id
            ORDER BY o.id DESC
            """
        )

    for order in orders:
        order["total_amount"] = round(float(order["total_amount"]), 2)
        order["created_at"] = str(order["created_at"])
        items = query_all(
            """
            SELECT oi.*, p.name AS product_name, p.product_code, p.image_url
            FROM order_items oi
            JOIN products p ON p.id = oi.product_id
            WHERE oi.order_id = ?
            """,
            (order["id"],),
        )
        for item in items:
            item["unit_price"] = round(float(item["unit_price"]), 2)
        order["items"] = items

    return jsonify({"orders": orders})


@order_bp.post("/api/orders")
@login_required(roles=["customer", "admin"])
def create_order():
    user = current_user()
    data = request.get_json(silent=True) or {}
    items = data.get("items") or []
    shipping_address = str(data.get("shipping_address", "")).strip() or "350 Fifth Avenue, New York, NY 10118"

    if not items:
        return jsonify({"error": "Your shopping bag is empty."}), 400

    validated_items: list[tuple[dict, int]] = []
    total_amount = 0.0

    for entry in items:
        try:
            pid = int(entry["product_id"])
            qty = int(entry["quantity"])
        except (KeyError, TypeError, ValueError):
            return jsonify({"error": "Invalid cart item specification."}), 400

        if qty <= 0:
            return jsonify({"error": "Item quantity must be at least 1."}), 400

        product = query_one("SELECT * FROM products WHERE id = ?", (pid,))
        if not product:
            return jsonify({"error": f"Product #{pid} no longer exists."}), 404
        if int(product["stock_quantity"]) < qty:
            return jsonify({"error": f"Insufficient stock for '{product['name']}' (available: {product['stock_quantity']})."}), 400

        validated_items.append((product, qty))
        total_amount += float(product["price"]) * qty

    total_amount = round(total_amount, 2)
    order_code = f"ORD-2026-{random.randint(1000, 9999)}"
    while query_one("SELECT id FROM orders WHERE order_code = ?", (order_code,)):
        order_code = f"ORD-2026-{random.randint(1000, 9999)}"

    order_id = execute(
        """
        INSERT INTO orders (order_code, customer_id, total_amount, order_status, shipping_address)
        VALUES (?, ?, ?, 'Processing', ?)
        """,
        (order_code, user["id"], total_amount, shipping_address),
    )

    alerts_triggered = []
    for product, qty in validated_items:
        execute(
            "INSERT INTO order_items (order_id, product_id, quantity, unit_price) VALUES (?, ?, ?, ?)",
            (order_id, product["id"], qty, float(product["price"])),
        )
        new_qty = int(product["stock_quantity"]) - qty
        new_status = compute_stock_status(new_qty, int(product["reorder_level"]))
        execute(
            "UPDATE products SET stock_quantity = ?, stock_status = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (new_qty, new_status, product["id"]),
        )
        if new_qty <= int(product["reorder_level"]):
            alert = publish_stock_alert(product["id"], product["name"], new_qty, int(product["reorder_level"]))
            alerts_triggered.append(alert)

    tracking_number = f"SL-TRK-{random.randint(10000, 99999)}"
    eta = (datetime.now(timezone.utc) + timedelta(days=4)).strftime("%Y-%m-%d")
    execute(
        """
        INSERT INTO shipments (tracking_number, direction, order_id, carrier, origin_location, destination_location, status, estimated_delivery)
        VALUES (?, 'outgoing', ?, 'StyleLane Express Air', 'Secaucus, NJ Fulfillment Hub', ?, 'Preparing', ?)
        """,
        (tracking_number, order_id, shipping_address, eta),
    )

    cache_service.invalidate_prefix("products:")
    cache_service.invalidate_prefix("analytics:")

    return (
        jsonify(
            {
                "order": {
                    "id": order_id,
                    "order_code": order_code,
                    "total_amount": total_amount,
                    "order_status": "Processing",
                    "tracking_number": tracking_number,
                    "estimated_delivery": eta,
                },
                "alerts_triggered": alerts_triggered,
            }
        ),
        201,
    )


@order_bp.get("/api/shipments")
@login_required(roles=["customer", "admin", "manager", "vendor"])
def list_shipments():
    user = current_user()
    direction = request.args.get("direction", "").strip().lower()

    if user["role"] == "customer":
        rows = query_all(
            """
            SELECT s.*, o.order_code, o.total_amount
            FROM shipments s
            JOIN orders o ON o.id = s.order_id
            WHERE o.customer_id = ?
            ORDER BY s.id DESC
            """,
            (user["id"],),
        )
    elif user["role"] == "vendor":
        rows = query_all(
            """
            SELECT s.*, rr.request_code, p.name AS product_name, rr.requested_quantity
            FROM shipments s
            JOIN restock_requests rr ON rr.id = s.restock_request_id
            JOIN products p ON p.id = rr.product_id
            WHERE rr.vendor_id = ? OR rr.vendor_id IS NULL
            ORDER BY s.id DESC
            """,
            (user["id"],),
        )
    else:
        sql = """
            SELECT s.*, o.order_code, rr.request_code, p.name AS product_name
            FROM shipments s
            LEFT JOIN orders o ON o.id = s.order_id
            LEFT JOIN restock_requests rr ON rr.id = s.restock_request_id
            LEFT JOIN products p ON p.id = rr.product_id
            WHERE 1=1
        """
        params: list = []
        if direction in {"incoming", "outgoing"}:
            sql += " AND s.direction = ?"
            params.append(direction)
        sql += " ORDER BY s.id DESC"
        rows = query_all(sql, tuple(params))

    for row in rows:
        row["updated_at"] = str(row["updated_at"])
    return jsonify({"shipments": rows})


@order_bp.patch("/api/shipments/<int:shipment_id>")
@login_required(roles=["admin", "manager", "vendor"])
def update_shipment(shipment_id: int):
    shipment = query_one("SELECT * FROM shipments WHERE id = ?", (shipment_id,))
    if not shipment:
        return jsonify({"error": "Shipment not found."}), 404

    user = current_user()
    if user["role"] == "vendor" and shipment["direction"] != "incoming":
        return jsonify({"error": "Vendors can only update incoming supply shipments."}), 403

    data = request.get_json(silent=True) or {}
    new_status = str(data.get("status", "")).strip()
    allowed_statuses = {"Preparing", "Dispatched", "In Transit", "Delivered"}
    if new_status not in allowed_statuses:
        return jsonify({"error": f"Status must be one of: {', '.join(sorted(allowed_statuses))}."}), 400

    execute(
        "UPDATE shipments SET status = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
        (new_status, shipment_id),
    )

    if shipment["order_id"]:
        execute(
            "UPDATE orders SET order_status = ? WHERE id = ?",
            (new_status, shipment["order_id"]),
        )

    cache_service.invalidate_prefix("analytics:")
    updated = query_one("SELECT * FROM shipments WHERE id = ?", (shipment_id,))
    return jsonify({"shipment": updated})
