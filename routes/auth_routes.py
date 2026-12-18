"""Authentication routes for login, registration, logout, and session status."""

from __future__ import annotations

from flask import Blueprint, jsonify, redirect, render_template, request, session, url_for

from routes import DASHBOARD_BY_ROLE, current_user
from services.cognito_service import authenticate_user, register_user

auth_bp = Blueprint("auth", __name__)


@auth_bp.get("/login")
def login_page():
    user = current_user()
    if user:
        return redirect(DASHBOARD_BY_ROLE.get(user["role"], "/"))
    return render_template("login.html", user=None)


@auth_bp.post("/login")
def login_submit():
    email = request.form.get("email", "")
    password = request.form.get("password", "")
    user, error = authenticate_user(email, password)
    if error or not user:
        return render_template("login.html", user=None, error=error or "Login failed."), 401

    session["user"] = user
    next_url = request.args.get("next") or DASHBOARD_BY_ROLE.get(user["role"], "/")
    return redirect(next_url)


@auth_bp.get("/register")
def register_page():
    user = current_user()
    if user:
        return redirect(DASHBOARD_BY_ROLE.get(user["role"], "/"))
    return render_template("register.html", user=None)


@auth_bp.post("/register")
def register_submit():
    full_name = request.form.get("full_name", "").strip()
    email = request.form.get("email", "").strip()
    password = request.form.get("password", "")
    role = request.form.get("role", "customer").strip().lower()

    # Public registration allows customer or vendor partner; admin/manager are assigned by Admin
    if role not in {"customer", "vendor"}:
        role = "customer"

    if len(full_name) < 2 or "@" not in email or len(password) < 6:
        return (
            render_template(
                "register.html",
                user=None,
                error="Please provide a valid name, email, and password (at least 6 characters).",
            ),
            400,
        )

    user, error = register_user(full_name, email, password, role=role)
    if error or not user:
        return render_template("register.html", user=None, error=error or "Registration failed."), 400

    session["user"] = user
    return redirect(DASHBOARD_BY_ROLE.get(user["role"], "/customer"))


@auth_bp.get("/logout")
@auth_bp.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("pages.home"))


@auth_bp.post("/api/auth/login")
def api_login():
    data = request.get_json(silent=True) or {}
    email = data.get("email", "")
    password = data.get("password", "")
    user, error = authenticate_user(email, password)
    if error or not user:
        return jsonify({"error": error or "Invalid credentials."}), 401
    session["user"] = user
    return jsonify({"user": user, "redirect": DASHBOARD_BY_ROLE.get(user["role"], "/")})


@auth_bp.post("/api/auth/register")
def api_register():
    data = request.get_json(silent=True) or {}
    full_name = str(data.get("full_name", "")).strip()
    email = str(data.get("email", "")).strip()
    password = str(data.get("password", ""))
    role = str(data.get("role", "customer")).strip().lower()
    if role not in {"customer", "vendor"}:
        role = "customer"

    if len(full_name) < 2 or "@" not in email or len(password) < 6:
        return jsonify({"error": "Valid name, email, and password (min 6 chars) are required."}), 400

    user, error = register_user(full_name, email, password, role=role)
    if error or not user:
        return jsonify({"error": error or "Registration failed."}), 400

    session["user"] = user
    return jsonify({"user": user, "redirect": DASHBOARD_BY_ROLE.get(user["role"], "/")}), 201


@auth_bp.post("/api/auth/logout")
def api_logout():
    session.clear()
    return jsonify({"message": "Logged out successfully."})


@auth_bp.get("/api/auth/me")
def api_me():
    user = current_user()
    if not user:
        return jsonify({"authenticated": False, "user": None})
    return jsonify({"authenticated": True, "user": user})
