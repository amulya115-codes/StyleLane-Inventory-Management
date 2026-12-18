"""Admin, analytics, user-role management, alerts, and CSV export routes."""

from __future__ import annotations

import csv
import io

from flask import Blueprint, Response, jsonify, request

from models.db import execute, query_all, query_one
from routes import current_user, login_required
from services.analytics_service import get_dashboard_analytics
from services.cognito_service import ALLOWED_ROLES
from services.sns_service import get_recent_alerts

admin_bp = Blueprint("admin_api", __name__)


@admin_bp.get("/api/analytics")
@login_required(roles=["admin", "manager", "vendor"])
def analytics():
    return jsonify(get_dashboard_analytics())


@admin_bp.get("/api/analytics/public")
def public_analytics():
    data = get_dashboard_analytics()
    return jsonify(
        {
            "kpis": {
                "total_products": data["kpis"]["total_products"],
                "total_units": data["kpis"]["total_units"],
                "in_stock_count": data["kpis"]["in_stock_count"],
                "low_stock_count": data["kpis"]["low_stock_count"],
            },
            "by_category": data["by_category"],
            "stock_availability": data["stock_availability"],
            "dataset_disclaimer": data["dataset_disclaimer"],
        }
    )


@admin_bp.get("/api/users")
@login_required(roles=["admin"])
def list_users():
    users = query_all(
        "SELECT id, full_name, email, role, auth_provider, is_active, created_at FROM users ORDER BY id ASC"
    )
    for u in users:
        u["is_active"] = bool(u["is_active"])
        u["created_at"] = str(u["created_at"])
    return jsonify({"users": users})


@admin_bp.patch("/api/users/<int:user_id>")
@login_required(roles=["admin"])
def update_user(user_id: int):
    target = query_one("SELECT * FROM users WHERE id = ?", (user_id,))
    if not target:
        return jsonify({"error": "User not found."}), 404

    me = current_user()
    data = request.get_json(silent=True) or {}
    new_role = str(data.get("role", target["role"])).strip().lower()
    is_active = bool(data.get("is_active", target["is_active"]))

    if new_role not in ALLOWED_ROLES:
        return jsonify({"error": "Invalid role specified."}), 400

    if me and me["id"] == user_id and (new_role != "admin" or not is_active):
        return jsonify({"error": "You cannot demote or deactivate your own active admin account."}), 400

    execute(
        "UPDATE users SET role = ?, is_active = ? WHERE id = ?",
        (new_role, 1 if is_active else 0, user_id),
    )
    updated = query_one(
        "SELECT id, full_name, email, role, auth_provider, is_active, created_at FROM users WHERE id = ?",
        (user_id,),
    )
    updated["is_active"] = bool(updated["is_active"])
    updated["created_at"] = str(updated["created_at"])
    return jsonify({"user": updated})


@admin_bp.get("/api/alerts")
@login_required(roles=["admin", "manager"])
def list_alerts():
    return jsonify({"alerts": get_recent_alerts(limit=30)})


@admin_bp.post("/api/alerts/<int:alert_id>/resolve")
@login_required(roles=["admin", "manager"])
def resolve_alert(alert_id: int):
    existing = query_one("SELECT id FROM stock_alerts WHERE id = ?", (alert_id,))
    if not existing:
        return jsonify({"error": "Alert not found."}), 404
    execute("UPDATE stock_alerts SET is_resolved = 1 WHERE id = ?", (alert_id,))
    return jsonify({"message": "Alert resolved."})


@admin_bp.get("/api/reports/inventory.csv")
@login_required(roles=["admin", "manager"])
def export_inventory_csv():
    products = query_all("SELECT * FROM products ORDER BY id ASC")
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "Product Code",
            "Name",
            "Category",
            "Section",
            "Price (USD)",
            "Stock Quantity",
            "Reorder Level",
            "Stock Status",
            "Inventory Value (USD)",
            "Season Tag",
        ]
    )
    for p in products:
        val = round(float(p["price"]) * int(p["stock_quantity"]), 2)
        writer.writerow(
            [
                p["product_code"],
                p["name"],
                p["category"],
                p["section"],
                f"{float(p['price']):.2f}",
                p["stock_quantity"],
                p["reorder_level"],
                p["stock_status"],
                f"{val:.2f}",
                p["season_tag"],
            ]
        )

    csv_bytes = output.getvalue()
    return Response(
        csv_bytes,
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=stylelane_inventory_report.csv"},
    )
