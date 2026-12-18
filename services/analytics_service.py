"""Analytics service powering Chart.js dashboards and inventory KPI reports."""

from __future__ import annotations

from typing import Any

from models.db import get_db_status, query_all, query_one
from services.cache_service import cache_service
from services.cognito_service import get_cognito_status
from services.sns_service import get_sns_status


def get_dashboard_analytics() -> dict[str, Any]:
    """Compute and cache comprehensive fashion inventory & sales analytics."""
    cached = cache_service.get("analytics:summary")
    if cached is not None:
        cached["cache_status"] = cache_service.stats()
        return cached

    summary = query_one(
        """
        SELECT
            COUNT(*) AS total_products,
            COALESCE(SUM(stock_quantity), 0) AS total_units,
            COALESCE(SUM(price * stock_quantity), 0) AS total_inventory_value,
            SUM(CASE WHEN stock_status = 'Low Stock' THEN 1 ELSE 0 END) AS low_stock_count,
            SUM(CASE WHEN stock_status = 'Out of Stock' THEN 1 ELSE 0 END) AS out_of_stock_count,
            SUM(CASE WHEN stock_status = 'In Stock' THEN 1 ELSE 0 END) AS in_stock_count
        FROM products
        """
    ) or {}

    customers_row = query_one("SELECT COUNT(*) AS cnt FROM users WHERE role = 'customer'")
    orders_row = query_one("SELECT COUNT(*) AS cnt, COALESCE(SUM(total_amount), 0) AS revenue FROM orders")

    by_category = query_all(
        """
        SELECT
            category,
            COUNT(*) AS product_count,
            COALESCE(SUM(stock_quantity), 0) AS total_units,
            COALESCE(SUM(price * stock_quantity), 0) AS category_value
        FROM products
        GROUP BY category
        ORDER BY category_value DESC
        """
    )

    low_stock_products = query_all(
        """
        SELECT id, product_code, name, category, price, stock_quantity, reorder_level, stock_status, image_url
        FROM products
        WHERE stock_quantity <= reorder_level
        ORDER BY stock_quantity ASC, name ASC
        """
    )

    monthly_sales = query_all(
        "SELECT month_label, units_sold, revenue_usd, dataset_source FROM monthly_sales_metrics ORDER BY id ASC"
    )

    # Fold live orders placed in current session into December bar for real-time responsiveness
    live_orders_revenue = float(orders_row["revenue"]) if orders_row else 0.0
    live_orders_units_row = query_one("SELECT COALESCE(SUM(quantity), 0) AS units FROM order_items")
    live_units = int(live_orders_units_row["units"]) if live_orders_units_row else 0
    if monthly_sales:
        monthly_sales[-1]["revenue_usd"] = round(float(monthly_sales[-1]["revenue_usd"]) + live_orders_revenue, 2)
        monthly_sales[-1]["units_sold"] = int(monthly_sales[-1]["units_sold"]) + live_units

    shipment_breakdown = query_all(
        """
        SELECT status, COUNT(*) AS count
        FROM shipments
        GROUP BY status
        ORDER BY count DESC
        """
    )

    payload = {
        "kpis": {
            "total_products": int(summary.get("total_products") or 0),
            "total_units": int(summary.get("total_units") or 0),
            "total_inventory_value": round(float(summary.get("total_inventory_value") or 0.0), 2),
            "total_customers": int(customers_row["cnt"]) if customers_row else 0,
            "total_orders": int(orders_row["cnt"]) if orders_row else 0,
            "total_order_revenue": round(live_orders_revenue, 2),
            "low_stock_count": int(summary.get("low_stock_count") or 0),
            "out_of_stock_count": int(summary.get("out_of_stock_count") or 0),
            "in_stock_count": int(summary.get("in_stock_count") or 0),
        },
        "by_category": [
            {
                "category": row["category"],
                "product_count": int(row["product_count"]),
                "total_units": int(row["total_units"]),
                "category_value": round(float(row["category_value"]), 2),
            }
            for row in by_category
        ],
        "stock_availability": [
            {"status": "In Stock", "count": int(summary.get("in_stock_count") or 0)},
            {"status": "Low Stock", "count": int(summary.get("low_stock_count") or 0)},
            {"status": "Out of Stock", "count": int(summary.get("out_of_stock_count") or 0)},
        ],
        "monthly_sales": [
            {
                "month_label": row["month_label"],
                "units_sold": int(row["units_sold"]),
                "revenue_usd": round(float(row["revenue_usd"]), 2),
                "dataset_source": row["dataset_source"],
            }
            for row in monthly_sales
        ],
        "low_stock_products": low_stock_products,
        "shipment_status": [
            {"status": row["status"], "count": int(row["count"])}
            for row in shipment_breakdown
        ],
        "cloud_services": {
            "database": get_db_status(),
            "cache": cache_service.stats(),
            "sns": get_sns_status(),
            "cognito": get_cognito_status(),
        },
        "dataset_disclaimer": "Sample Zara US dataset-inspired fashion inventory data for demonstration only; not official live Zara inventory.",
    }
    cache_service.set("analytics:summary", payload)
    payload["cache_status"] = cache_service.stats()
    return payload
