"""Comprehensive automated test suite for StyleLane Fashion Inventory Management System."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest

# Isolate tests on a fresh temporary SQLite database before importing app
_tmp_dir = tempfile.TemporaryDirectory()
os.environ["DB_BACKEND"] = "sqlite"
os.environ["SQLITE_DB_PATH"] = str(Path(_tmp_dir.name) / "test_stylelane.db")
os.environ["USE_REDIS"] = "false"
os.environ["USE_AWS_SNS"] = "false"
os.environ["USE_AWS_COGNITO"] = "false"

from app import create_app  # noqa: E402
from config import Config  # noqa: E402


@pytest.fixture()
def client():
    Config.SQLITE_DB_PATH = os.environ["SQLITE_DB_PATH"]
    app = create_app()
    app.config["TESTING"] = True
    with app.test_client() as test_client:
        yield test_client


def login_as(client, email: str, password: str):
    return client.post(
        "/api/auth/login",
        json={"email": email, "password": password},
    )


def test_homepage_and_15_products_render(client):
    res = client.get("/")
    assert res.status_code == 200
    html = res.get_data(as_text=True)
    assert "StyleLane" in html
    assert "Where Fashion Meets Innovation" in html
    assert "Style is a way to say who you are without having to speak." in html

    # Verify all 15 products and unique image paths exist on disk
    api_res = client.get("/api/products")
    assert api_res.status_code == 200
    products = api_res.get_json()["products"]
    assert len(products) >= 15

    image_urls = [p["image_url"] for p in products]
    assert len(set(image_urls)) == len(products), "Every product must have a unique image"
    for p in products:
        rel = p["image_url"].lstrip("/")
        assert (Config.BASE_DIR / rel).exists(), f"Missing image file: {rel}"


def test_rbac_protects_role_dashboards(client):
    # Unauthenticated redirect to login
    assert client.get("/admin").status_code == 302
    assert client.get("/manager").status_code == 302
    assert client.get("/vendor").status_code == 302
    assert client.get("/customer").status_code == 302

    # Customer cannot open admin/manager/vendor
    res = login_as(client, "customer@stylelane.com", "Customer@123")
    assert res.status_code == 200
    assert client.get("/customer").status_code == 200
    assert client.get("/admin").status_code == 403
    assert client.get("/manager").status_code == 403
    assert client.get("/vendor").status_code == 403


def test_admin_crud_analytics_and_user_management(client):
    assert login_as(client, "admin@stylelane.com", "Admin@123").status_code == 200
    assert client.get("/admin").status_code == 200

    # Create product with low stock -> triggers alert & Low Stock status
    create_res = client.post(
        "/api/products",
        json={
            "name": "Cashmere Wrap Cape",
            "category": "Outerwear & Tailoring",
            "description": "Luxurious neutral cashmere cape.",
            "price": 195.0,
            "stock_quantity": 5,
            "reorder_level": 10,
            "image_url": "/static/images/products/winter-woolen-coat.jpg",
        },
    )
    assert create_res.status_code == 201
    created = create_res.get_json()["product"]
    assert created["stock_status"] == "Low Stock"
    assert create_res.get_json()["alert"]["triggered"] is True

    # Update product stock to healthy level
    upd_res = client.put(
        f"/api/products/{created['id']}",
        json={"stock_quantity": 25},
    )
    assert upd_res.status_code == 200
    assert upd_res.get_json()["product"]["stock_status"] == "In Stock"

    # Analytics & CSV report
    analytics_res = client.get("/api/analytics")
    assert analytics_res.status_code == 200
    assert analytics_res.get_json()["kpis"]["total_products"] >= 16

    csv_res = client.get("/api/reports/inventory.csv")
    assert csv_res.status_code == 200
    assert "Cashmere Wrap Cape" in csv_res.get_data(as_text=True)

    # Delete test product
    del_res = client.delete(f"/api/products/{created['id']}")
    assert del_res.status_code == 200


def test_customer_checkout_and_shipment_tracking(client):
    assert login_as(client, "customer@stylelane.com", "Customer@123").status_code == 200
    products = client.get("/api/products").get_json()["products"]
    target = next(p for p in products if p["stock_quantity"] >= 5)
    initial_stock = target["stock_quantity"]

    order_res = client.post(
        "/api/orders",
        json={
            "shipping_address": "100 Fifth Ave, New York, NY",
            "items": [{"product_id": target["id"], "quantity": 2}],
        },
    )
    assert order_res.status_code == 201
    order_data = order_res.get_json()["order"]
    assert order_data["tracking_number"].startswith("SL-TRK-")

    updated_prod = client.get(f"/api/products/{target['id']}").get_json()["product"]
    assert updated_prod["stock_quantity"] == initial_stock - 2

    ship_res = client.get("/api/shipments")
    assert ship_res.status_code == 200
    assert any(s["tracking_number"] == order_data["tracking_number"] for s in ship_res.get_json()["shipments"])


def test_manager_restock_and_vendor_delivery_replenishment(client):
    # Manager creates restock request for out-of-stock item (SL-1015)
    assert login_as(client, "manager@stylelane.com", "Manager@123").status_code == 200
    assert client.get("/manager").status_code == 200
    products = client.get("/api/products").get_json()["products"]
    out_item = next(p for p in products if p["product_code"] == "SL-1015")
    before_qty = out_item["stock_quantity"]

    rst_res = client.post(
        "/api/restock-requests",
        json={"product_id": out_item["id"], "requested_quantity": 20, "notes": "Urgent demo restock"},
    )
    assert rst_res.status_code == 201
    req_id = rst_res.get_json()["restock_request"]["id"]

    # Vendor logs in and marks Delivered -> auto-increments store stock
    assert login_as(client, "vendor@stylelane.com", "Vendor@123").status_code == 200
    assert client.get("/vendor").status_code == 200
    deliv_res = client.patch(
        f"/api/restock-requests/{req_id}",
        json={"supplied_quantity": 20, "status": "Delivered"},
    )
    assert deliv_res.status_code == 200
    assert deliv_res.get_json()["restock_request"]["status"] == "Delivered"

    after_item = client.get(f"/api/products/{out_item['id']}").get_json()["product"]
    assert after_item["stock_quantity"] == before_qty + 20
    assert after_item["stock_status"] == "In Stock"


def test_registration_and_logout(client):
    reg_res = client.post(
        "/api/auth/register",
        json={
            "full_name": "Clara Moreau",
            "email": "clara@example.com",
            "password": "Password123!",
            "role": "customer",
        },
    )
    assert reg_res.status_code == 201
    assert reg_res.get_json()["user"]["role"] == "customer"

    me_res = client.get("/api/auth/me")
    assert me_res.get_json()["authenticated"] is True

    client.post("/api/auth/logout")
    assert client.get("/api/auth/me").get_json()["authenticated"] is False
