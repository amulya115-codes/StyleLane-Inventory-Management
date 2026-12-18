"""HTML page routes and health endpoint."""

from __future__ import annotations

from flask import Blueprint, jsonify, render_template

from models.db import get_db_status, query_all
from routes import current_user, login_required
from services.cache_service import cache_service
from services.cognito_service import get_cognito_status
from services.sns_service import get_sns_status

page_bp = Blueprint("pages", __name__)


@page_bp.get("/")
def home():
    products = query_all("SELECT * FROM products ORDER BY id ASC")
    categories = sorted({p["category"] for p in products})
    return render_template(
        "index.html",
        user=current_user(),
        products=products,
        categories=categories,
        active_page="home",
    )


@page_bp.get("/customer")
@login_required(roles=["customer"])
def customer_dashboard():
    return render_template("customer.html", user=current_user(), active_page="customer")


@page_bp.get("/admin")
@login_required(roles=["admin"])
def admin_dashboard():
    return render_template("admin.html", user=current_user(), active_page="admin")


@page_bp.get("/manager")
@login_required(roles=["manager"])
def manager_dashboard():
    return render_template("manager.html", user=current_user(), active_page="manager")


@page_bp.get("/vendor")
@login_required(roles=["vendor"])
def vendor_dashboard():
    return render_template("vendor.html", user=current_user(), active_page="vendor")


@page_bp.get("/health")
def health_check():
    return jsonify(
        {
            "status": "healthy",
            "service": "StyleLane Inventory API",
            "cloud": {
                "database": get_db_status(),
                "cache": cache_service.stats(),
                "sns": get_sns_status(),
                "cognito": get_cognito_status(),
            },
        }
    )
