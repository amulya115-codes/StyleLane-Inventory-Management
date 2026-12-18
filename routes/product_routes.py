"""REST API routes for fashion products and inventory quantity management."""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from config import Config
from models.db import compute_stock_status, execute, query_all, query_one
from routes import current_user, login_required
from services.cache_service import cache_service
from services.sns_service import publish_stock_alert, resolve_alerts_for_product

product_bp = Blueprint("products", __name__)


def _serialize_product(row: dict) -> dict:
    return {
        "id": int(row["id"]),
        "product_code": row["product_code"],
        "name": row["name"],
        "category": row["category"],
        "section": row["section"],
        "description": row["description"],
        "price": round(float(row["price"]), 2),
        "stock_quantity": int(row["stock_quantity"]),
        "reorder_level": int(row["reorder_level"]),
        "stock_status": row["stock_status"],
        "image_url": row["image_url"],
        "vendor_id": row["vendor_id"],
        "season_tag": row["season_tag"],
        "is_featured": bool(row["is_featured"]),
        "updated_at": str(row["updated_at"]),
    }


@product_bp.get("/api/products")
def list_products():
    q = request.args.get("q", "").strip().lower()
    category = request.args.get("category", "").strip()
    status = request.args.get("status", "").strip()
    vendor_only = request.args.get("mine", "").strip().lower() == "true"

    user = current_user()
    vendor_filter = user["id"] if (vendor_only and user and user["role"] == "vendor") else None

    cache_key = f"products:list:{q}:{category}:{status}:{vendor_filter}"
    cached = cache_service.get(cache_key)
    if cached is not None:
        return jsonify({"products": cached, "cached": True})

    sql = "SELECT * FROM products WHERE 1=1"
    params: list = []

    if q:
        sql += " AND (LOWER(name) LIKE ? OR LOWER(product_code) LIKE ? OR LOWER(category) LIKE ? OR LOWER(description) LIKE ?)"
        like = f"%{q}%"
        params.extend([like, like, like, like])
    if category and category.lower() != "all":
        sql += " AND category = ?"
        params.append(category)
    if status and status.lower() != "all":
        sql += " AND stock_status = ?"
        params.append(status)
    if vendor_filter is not None:
        sql += " AND vendor_id = ?"
        params.append(vendor_filter)

    sql += " ORDER BY id ASC"
    rows = [_serialize_product(r) for r in query_all(sql, tuple(params))]
    cache_service.set(cache_key, rows)
    return jsonify({"products": rows, "cached": False})


@product_bp.get("/api/products/<int:product_id>")
def get_product(product_id: int):
    cache_key = f"products:item:{product_id}"
    cached = cache_service.get(cache_key)
    if cached is not None:
        return jsonify({"product": cached, "cached": True})

    row = query_one("SELECT * FROM products WHERE id = ?", (product_id,))
    if not row:
        return jsonify({"error": "Product not found."}), 404
    serialized = _serialize_product(row)
    cache_service.set(cache_key, serialized)
    return jsonify({"product": serialized, "cached": False})


@product_bp.post("/api/products")
@login_required(roles=["admin", "manager"])
def create_product():
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()
    category = str(data.get("category", "")).strip()
    description = str(data.get("description", "")).strip()
    section = str(data.get("section", "WOMENSWEAR")).strip().upper() or "WOMENSWEAR"
    season_tag = str(data.get("season_tag", "SS26 Atelier")).strip() or "SS26 Atelier"
    image_url = str(data.get("image_url", "")).strip() or "/static/images/products/floral-summer-dress.jpg"

    try:
        price = float(data.get("price", 0))
        stock_quantity = int(data.get("stock_quantity", 0))
        reorder_level = int(data.get("reorder_level", Config.LOW_STOCK_THRESHOLD))
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid numeric fields for price or stock."}), 400

    if not name or not category or not description or price <= 0 or stock_quantity < 0:
        return jsonify({"error": "Name, category, description, positive price, and non-negative stock are required."}), 400

    product_code = str(data.get("product_code", "")).strip().upper()
    if not product_code:
        max_row = query_one("SELECT COALESCE(MAX(id), 15) AS max_id FROM products")
        next_num = 1001 + int(max_row["max_id"])
        product_code = f"SL-{next_num}"

    if query_one("SELECT id FROM products WHERE product_code = ?", (product_code,)):
        return jsonify({"error": f"Product code {product_code} already exists."}), 409

    vendor = query_one("SELECT id FROM users WHERE role = 'vendor' ORDER BY id ASC LIMIT 1")
    vendor_id = data.get("vendor_id") or (vendor["id"] if vendor else None)
    stock_status = compute_stock_status(stock_quantity, reorder_level)

    new_id = execute(
        """
        INSERT INTO products (
            product_code, name, category, section, description, price,
            stock_quantity, reorder_level, stock_status, image_url, vendor_id, season_tag, is_featured
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
        """,
        (
            product_code,
            name,
            category,
            section,
            description,
            round(price, 2),
            stock_quantity,
            reorder_level,
            stock_status,
            image_url,
            vendor_id,
            season_tag,
        ),
    )

    alert_info = publish_stock_alert(new_id, name, stock_quantity, reorder_level)
    cache_service.invalidate_prefix("products:")
    cache_service.invalidate_prefix("analytics:")

    created = query_one("SELECT * FROM products WHERE id = ?", (new_id,))
    return jsonify({"product": _serialize_product(created), "alert": alert_info}), 201


@product_bp.put("/api/products/<int:product_id>")
@login_required(roles=["admin", "manager"])
def update_product(product_id: int):
    existing = query_one("SELECT * FROM products WHERE id = ?", (product_id,))
    if not existing:
        return jsonify({"error": "Product not found."}), 404

    data = request.get_json(silent=True) or {}
    name = str(data.get("name", existing["name"])).strip()
    category = str(data.get("category", existing["category"])).strip()
    section = str(data.get("section", existing["section"])).strip().upper()
    description = str(data.get("description", existing["description"])).strip()
    image_url = str(data.get("image_url", existing["image_url"])).strip() or existing["image_url"]
    season_tag = str(data.get("season_tag", existing["season_tag"])).strip()

    try:
        price = float(data.get("price", existing["price"]))
        stock_quantity = int(data.get("stock_quantity", existing["stock_quantity"]))
        reorder_level = int(data.get("reorder_level", existing["reorder_level"]))
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid numeric values."}), 400

    if not name or not category or price <= 0 or stock_quantity < 0:
        return jsonify({"error": "Invalid product attributes."}), 400

    stock_status = compute_stock_status(stock_quantity, reorder_level)

    execute(
        """
        UPDATE products
        SET name = ?, category = ?, section = ?, description = ?, price = ?,
            stock_quantity = ?, reorder_level = ?, stock_status = ?, image_url = ?,
            season_tag = ?, updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
        """,
        (
            name,
            category,
            section,
            description,
            round(price, 2),
            stock_quantity,
            reorder_level,
            stock_status,
            image_url,
            season_tag,
            product_id,
        ),
    )

    alert_info = {"triggered": False}
    if stock_quantity <= reorder_level:
        alert_info = publish_stock_alert(product_id, name, stock_quantity, reorder_level)
    else:
        resolve_alerts_for_product(product_id)

    cache_service.invalidate_prefix("products:")
    cache_service.invalidate_prefix("analytics:")

    updated = query_one("SELECT * FROM products WHERE id = ?", (product_id,))
    return jsonify({"product": _serialize_product(updated), "alert": alert_info})


@product_bp.patch("/api/products/<int:product_id>/stock")
@login_required(roles=["admin", "manager"])
def update_product_stock(product_id: int):
    existing = query_one("SELECT * FROM products WHERE id = ?", (product_id,))
    if not existing:
        return jsonify({"error": "Product not found."}), 404

    data = request.get_json(silent=True) or {}
    try:
        new_qty = int(data["stock_quantity"])
    except (KeyError, TypeError, ValueError):
        return jsonify({"error": "Valid integer stock_quantity is required."}), 400

    if new_qty < 0:
        return jsonify({"error": "Stock quantity cannot be negative."}), 400

    reorder_level = int(existing["reorder_level"])
    stock_status = compute_stock_status(new_qty, reorder_level)

    execute(
        "UPDATE products SET stock_quantity = ?, stock_status = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
        (new_qty, stock_status, product_id),
    )

    alert_info = {"triggered": False}
    if new_qty <= reorder_level:
        alert_info = publish_stock_alert(product_id, existing["name"], new_qty, reorder_level)
    else:
        resolve_alerts_for_product(product_id)

    cache_service.invalidate_prefix("products:")
    cache_service.invalidate_prefix("analytics:")

    updated = query_one("SELECT * FROM products WHERE id = ?", (product_id,))
    return jsonify({"product": _serialize_product(updated), "alert": alert_info})


@product_bp.delete("/api/products/<int:product_id>")
@login_required(roles=["admin"])
def delete_product(product_id: int):
    existing = query_one("SELECT id, name FROM products WHERE id = ?", (product_id,))
    if not existing:
        return jsonify({"error": "Product not found."}), 404

    execute("DELETE FROM products WHERE id = ?", (product_id,))
    cache_service.invalidate_prefix("products:")
    cache_service.invalidate_prefix("analytics:")
    return jsonify({"message": f"Deleted product '{existing['name']}'."})
