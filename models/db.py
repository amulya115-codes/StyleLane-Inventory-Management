"""Unified database layer for StyleLane.

Supports AWS RDS MySQL (via PyMySQL) in production and SQLite locally as a
zero-configuration development fallback.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from werkzeug.security import generate_password_hash

from config import Config

try:
    import pymysql
    from pymysql.cursors import DictCursor
except ImportError:
    pymysql = None
    DictCursor = None


def compute_stock_status(quantity: int, reorder_level: int = 10) -> str:
    """Return canonical stock status based on quantity and reorder threshold."""
    if quantity <= 0:
        return "Out of Stock"
    if quantity <= reorder_level:
        return "Low Stock"
    return "In Stock"


def _is_mysql() -> bool:
    return Config.DB_BACKEND == "mysql" and pymysql is not None


def get_db_status() -> dict[str, Any]:
    """Return active database backend metadata for health & cloud telemetry."""
    if _is_mysql():
        return {
            "backend": "AWS RDS MySQL",
            "host": Config.RDS_HOST,
            "database": Config.RDS_DB_NAME,
            "mode": "cloud",
        }
    return {
        "backend": "SQLite (Local Fallback)",
        "path": Config.SQLITE_DB_PATH,
        "mode": "local",
    }


def _get_connection():
    if _is_mysql():
        return pymysql.connect(
            host=Config.RDS_HOST,
            port=Config.RDS_PORT,
            user=Config.RDS_USER,
            password=Config.RDS_PASSWORD,
            database=Config.RDS_DB_NAME,
            cursorclass=DictCursor,
            autocommit=False,
        )

    db_path = Path(Config.SQLITE_DB_PATH)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def _adapt_sql(sql: str) -> str:
    if _is_mysql():
        return sql.replace("?", "%s")
    return sql


def query_all(sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
    """Execute a SELECT query and return all rows as dictionaries."""
    conn = _get_connection()
    try:
        if _is_mysql():
            with conn.cursor() as cur:
                cur.execute(_adapt_sql(sql), params)
                return list(cur.fetchall())
        cur = conn.execute(_adapt_sql(sql), params)
        rows = [dict(row) for row in cur.fetchall()]
        return rows
    finally:
        conn.close()


def query_one(sql: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
    """Execute a SELECT query and return the first row or None."""
    conn = _get_connection()
    try:
        if _is_mysql():
            with conn.cursor() as cur:
                cur.execute(_adapt_sql(sql), params)
                return cur.fetchone()
        cur = conn.execute(_adapt_sql(sql), params)
        row = cur.fetchone()
        return dict(row) if row is not None else None
    finally:
        conn.close()


def execute(sql: str, params: tuple[Any, ...] = ()) -> int:
    """Execute an INSERT, UPDATE, or DELETE statement and return lastrowid or rowcount."""
    conn = _get_connection()
    try:
        if _is_mysql():
            with conn.cursor() as cur:
                cur.execute(_adapt_sql(sql), params)
                last_id = cur.lastrowid
                row_count = cur.rowcount
            conn.commit()
            return last_id or row_count
        cur = conn.execute(_adapt_sql(sql), params)
        conn.commit()
        return cur.lastrowid if cur.lastrowid else cur.rowcount
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _create_sqlite_schema(conn: sqlite3.Connection) -> None:
    schema_path = Config.BASE_DIR / "database" / "schema.sql"
    raw_sql = schema_path.read_text(encoding="utf-8")
    sqlite_sql = raw_sql.replace("INTEGER PRIMARY KEY AUTO_INCREMENT", "INTEGER PRIMARY KEY AUTOINCREMENT")
    conn.executescript(sqlite_sql)


def _create_mysql_schema(conn) -> None:
    schema_path = Config.BASE_DIR / "database" / "schema.sql"
    raw_sql = schema_path.read_text(encoding="utf-8")
    statements = [stmt.strip() for stmt in raw_sql.split(";") if stmt.strip()]
    with conn.cursor() as cur:
        for stmt in statements:
            cur.execute(stmt)
    conn.commit()


def init_db() -> None:
    """Initialize database schema and seed initial Zara-inspired demo dataset if empty."""
    conn = _get_connection()
    try:
        if _is_mysql():
            _create_mysql_schema(conn)
        else:
            _create_sqlite_schema(conn)
    finally:
        conn.close()

    existing_users = query_one("SELECT COUNT(*) AS cnt FROM users")
    if existing_users and existing_users["cnt"] == 0:
        _seed_users()

    existing_products = query_one("SELECT COUNT(*) AS cnt FROM products")
    if existing_products and existing_products["cnt"] == 0:
        _seed_sample_products_and_metrics()
        _seed_orders_shipments_restocks_alerts()


def _seed_users() -> None:
    demo_users = [
        ("Aria Vance", "admin@stylelane.com", "Admin@123", "admin"),
        ("Julian Mercer", "manager@stylelane.com", "Manager@123", "manager"),
        ("Atelier Luxe Supply Co.", "vendor@stylelane.com", "Vendor@123", "vendor"),
        ("Elena Rostova", "customer@stylelane.com", "Customer@123", "customer"),
        ("Sophia Laurent", "sophia@stylelane.com", "Customer@123", "customer"),
    ]
    for full_name, email, raw_password, role in demo_users:
        execute(
            """
            INSERT INTO users (full_name, email, password_hash, role, auth_provider, is_active)
            VALUES (?, ?, ?, ?, 'local', 1)
            """,
            (full_name, email, generate_password_hash(raw_password), role),
        )


def _strip_sql_comments(sql: str) -> str:
    return "\n".join(
        line for line in sql.splitlines() if not line.strip().startswith("--")
    )


def _seed_sample_products_and_metrics() -> None:
    sample_path = Config.BASE_DIR / "database" / "sample_data.sql"
    raw_sql = _strip_sql_comments(sample_path.read_text(encoding="utf-8"))
    statements = [stmt.strip() for stmt in raw_sql.split(";") if stmt.strip()]

    vendor = query_one("SELECT id FROM users WHERE role = 'vendor' ORDER BY id ASC LIMIT 1")
    vendor_id = vendor["id"] if vendor else None

    conn = _get_connection()
    try:
        if _is_mysql():
            with conn.cursor() as cur:
                for stmt in statements:
                    cur.execute(stmt)
            conn.commit()
        else:
            for stmt in statements:
                conn.execute(stmt)
            conn.commit()
    finally:
        conn.close()

    if vendor_id is not None:
        execute("UPDATE products SET vendor_id = ? WHERE vendor_id IS NULL OR vendor_id = 3", (vendor_id,))


def _seed_orders_shipments_restocks_alerts() -> None:
    customer = query_one("SELECT id FROM users WHERE email = 'customer@stylelane.com'")
    customer2 = query_one("SELECT id FROM users WHERE email = 'sophia@stylelane.com'")
    manager = query_one("SELECT id FROM users WHERE role = 'manager' LIMIT 1")
    vendor = query_one("SELECT id FROM users WHERE role = 'vendor' LIMIT 1")

    c1_id = customer["id"] if customer else 4
    c2_id = customer2["id"] if customer2 else c1_id
    mgr_id = manager["id"] if manager else 2
    vnd_id = vendor["id"] if vendor else 3

    p_summer = query_one("SELECT id, price FROM products WHERE product_code = 'SL-1001'")
    p_gown = query_one("SELECT id, price FROM products WHERE product_code = 'SL-1002'")
    p_saree = query_one("SELECT id, price FROM products WHERE product_code = 'SL-1006'")
    p_blazer = query_one("SELECT id, price FROM products WHERE product_code = 'SL-1005'")
    p_lehenga = query_one("SELECT id, price FROM products WHERE product_code = 'SL-1012'")
    p_midi = query_one("SELECT id, price FROM products WHERE product_code = 'SL-1015'")

    if p_summer and p_gown:
        o1_total = round(float(p_summer["price"]) + float(p_gown["price"]), 2)
        o1_id = execute(
            """
            INSERT INTO orders (order_code, customer_id, total_amount, order_status, shipping_address)
            VALUES (?, ?, ?, ?, ?)
            """,
            ("ORD-2026-8841", c1_id, o1_total, "In Transit", "450 Lexington Ave, Suite 14B, New York, NY 10017"),
        )
        execute(
            "INSERT INTO order_items (order_id, product_id, quantity, unit_price) VALUES (?, ?, ?, ?)",
            (o1_id, p_summer["id"], 1, p_summer["price"]),
        )
        execute(
            "INSERT INTO order_items (order_id, product_id, quantity, unit_price) VALUES (?, ?, ?, ?)",
            (o1_id, p_gown["id"], 1, p_gown["price"]),
        )
        execute(
            """
            INSERT INTO shipments (tracking_number, direction, order_id, carrier, origin_location, destination_location, status, estimated_delivery)
            VALUES (?, 'outgoing', ?, ?, ?, ?, ?, ?)
            """,
            (
                "SL-TRK-90124",
                o1_id,
                "StyleLane Express Air",
                "Secaucus, NJ Fulfillment Hub",
                "New York, NY 10017",
                "In Transit",
                "2026-12-20",
            ),
        )

    if p_saree:
        o2_id = execute(
            """
            INSERT INTO orders (order_code, customer_id, total_amount, order_status, shipping_address)
            VALUES (?, ?, ?, ?, ?)
            """,
            ("ORD-2026-8795", c1_id, float(p_saree["price"]), "Delivered", "450 Lexington Ave, Suite 14B, New York, NY 10017"),
        )
        execute(
            "INSERT INTO order_items (order_id, product_id, quantity, unit_price) VALUES (?, ?, ?, ?)",
            (o2_id, p_saree["id"], 1, p_saree["price"]),
        )
        execute(
            """
            INSERT INTO shipments (tracking_number, direction, order_id, carrier, origin_location, destination_location, status, estimated_delivery)
            VALUES (?, 'outgoing', ?, ?, ?, ?, ?, ?)
            """,
            (
                "SL-TRK-88410",
                o2_id,
                "StyleLane White Glove",
                "Newark Couture Vault",
                "New York, NY 10017",
                "Delivered",
                "2026-12-11",
            ),
        )

    if p_blazer:
        o3_id = execute(
            """
            INSERT INTO orders (order_code, customer_id, total_amount, order_status, shipping_address)
            VALUES (?, ?, ?, ?, ?)
            """,
            ("ORD-2026-8852", c2_id, float(p_blazer["price"]) * 2, "Dispatched", "712 Fifth Avenue, New York, NY 10019"),
        )
        execute(
            "INSERT INTO order_items (order_id, product_id, quantity, unit_price) VALUES (?, ?, ?, ?)",
            (o3_id, p_blazer["id"], 2, p_blazer["price"]),
        )
        execute(
            """
            INSERT INTO shipments (tracking_number, direction, order_id, carrier, origin_location, destination_location, status, estimated_delivery)
            VALUES (?, 'outgoing', ?, ?, ?, ?, ?, ?)
            """,
            (
                "SL-TRK-90255",
                o3_id,
                "FedEx Priority Fashion",
                "Secaucus, NJ Fulfillment Hub",
                "New York, NY 10019",
                "Dispatched",
                "2026-12-19",
            ),
        )

    # Seed Restock Requests & Incoming Vendor Shipments
    if p_midi and p_lehenga and p_blazer:
        r1_id = execute(
            """
            INSERT INTO restock_requests (request_code, product_id, requested_by, vendor_id, requested_quantity, supplied_quantity, status, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            ("RST-401", p_midi["id"], mgr_id, vnd_id, 30, 30, "In Transit", "Urgent replenishment for out-of-stock SS26 Garden Midi Dress."),
        )
        execute(
            """
            INSERT INTO shipments (tracking_number, direction, restock_request_id, carrier, origin_location, destination_location, status, estimated_delivery)
            VALUES (?, 'incoming', ?, ?, ?, ?, ?, ?)
            """,
            (
                "SL-IN-55102",
                r1_id,
                "Atelier Freight Express",
                "Milan Textile Hub",
                "StyleLane Secaucus Warehouse",
                "In Transit",
                "2026-12-21",
            ),
        )

        r2_id = execute(
            """
            INSERT INTO restock_requests (request_code, product_id, requested_by, vendor_id, requested_quantity, supplied_quantity, status, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            ("RST-402", p_lehenga["id"], mgr_id, vnd_id, 12, 0, "Requested", "Bridal couture high-demand restock before winter wedding season."),
        )
        execute(
            """
            INSERT INTO shipments (tracking_number, direction, restock_request_id, carrier, origin_location, destination_location, status, estimated_delivery)
            VALUES (?, 'incoming', ?, ?, ?, ?, ?, ?)
            """,
            (
                "SL-IN-55188",
                r2_id,
                "Heritage Couture Logistics",
                "Jaipur Artisan Atelier",
                "StyleLane Secaucus Warehouse",
                "Preparing",
                "2026-12-24",
            ),
        )

        execute(
            """
            INSERT INTO restock_requests (request_code, product_id, requested_by, vendor_id, requested_quantity, supplied_quantity, status, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            ("RST-403", p_blazer["id"], mgr_id, vnd_id, 25, 25, "Approved", "Tailored camel wool blazer Q1 replenishment."),
        )

    # Seed Low-Stock & Out-of-Stock Alerts
    low_items = query_all("SELECT id, name, stock_quantity, stock_status FROM products WHERE stock_status IN ('Low Stock', 'Out of Stock')")
    for item in low_items:
        alert_type = "OUT_OF_STOCK" if item["stock_quantity"] <= 0 else "LOW_STOCK"
        msg = (
            f"URGENT: '{item['name']}' is out of stock (0 units left). Immediate vendor restock recommended."
            if item["stock_quantity"] <= 0
            else f"Low stock alert: '{item['name']}' has only {item['stock_quantity']} units remaining."
        )
        execute(
            "INSERT INTO stock_alerts (product_id, alert_type, message, channel) VALUES (?, ?, ?, ?)",
            (item["id"], alert_type, msg, "SNS_LOCAL_SIM"),
        )
