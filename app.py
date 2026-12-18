"""Main Flask application factory and entry point for StyleLane."""

from __future__ import annotations

from flask import Flask, jsonify, render_template
from jinja2 import ChoiceLoader, FileSystemLoader

from config import Config
from models.db import init_db
from routes import current_user
from routes.admin_routes import admin_bp
from routes.auth_routes import auth_bp
from routes.order_routes import order_bp
from routes.page_routes import page_bp
from routes.product_routes import product_bp
from routes.restock_routes import restock_bp


def create_app() -> Flask:
    """Create and configure the StyleLane Flask application."""
    app = Flask(
        __name__,
        static_folder="static",
        template_folder="frontend",
    )
    app.config.from_object(Config)

    # Allow templates to extend shared layouts in templates/ while keeping pages in frontend/
    app.jinja_loader = ChoiceLoader(
        [
            FileSystemLoader(str(Config.BASE_DIR / "frontend")),
            FileSystemLoader(str(Config.BASE_DIR / "templates")),
        ]
    )

    init_db()

    app.register_blueprint(page_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(product_bp)
    app.register_blueprint(order_bp)
    app.register_blueprint(restock_bp)
    app.register_blueprint(admin_bp)

    @app.errorhandler(404)
    def handle_404(err):
        if hasattr(err, "description") and "/api/" in getattr(err, "description", ""):
            return jsonify({"error": "Resource not found."}), 404
        return render_template("unauthorized.html", user=current_user(), allowed_dashboard="/", not_found=True), 404

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=Config.PORT, debug=Config.DEBUG)
