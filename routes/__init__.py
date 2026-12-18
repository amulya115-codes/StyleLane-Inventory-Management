"""Route decorators and role-based access control helpers."""

from __future__ import annotations

from functools import wraps
from typing import Callable, Iterable

from flask import jsonify, redirect, render_template, request, session, url_for


DASHBOARD_BY_ROLE = {
    "customer": "/customer",
    "admin": "/admin",
    "manager": "/manager",
    "vendor": "/vendor",
}


def current_user() -> dict | None:
    """Return the logged-in user dictionary stored in the session, or None."""
    return session.get("user")


def login_required(roles: Iterable[str] | None = None) -> Callable:
    """Protect page and API routes with authentication and optional role checking."""
    allowed = set(roles) if roles is not None else None

    def decorator(fn: Callable) -> Callable:
        @wraps(fn)
        def wrapper(*args, **kwargs):
            user = current_user()
            is_api = request.path.startswith("/api/")

            if not user:
                if is_api:
                    return jsonify({"error": "Authentication required."}), 401
                return redirect(url_for("auth.login_page", next=request.path))

            if allowed is not None and user.get("role") not in allowed:
                if is_api:
                    return jsonify({"error": "Forbidden: insufficient role permissions."}), 403
                return (
                    render_template(
                        "unauthorized.html",
                        user=user,
                        allowed_dashboard=DASHBOARD_BY_ROLE.get(user.get("role", "customer"), "/"),
                    ),
                    403,
                )

            return fn(*args, **kwargs)

        return wrapper

    return decorator
