"""Main Flask application factory and entry point for MedFind."""

from __future__ import annotations

import logging
import os
from datetime import timedelta

from flask import Flask, jsonify, render_template, request
from werkzeug.middleware.proxy_fix import ProxyFix

from config import Config
from database.db import db_session, get_db_status, init_db
from routes import (
    admin_bp,
    auth_bp,
    inventory_bp,
    medicine_bp,
    pharmacy_bp,
    user_bp,
)
from routes.security import get_csrf_token, get_current_user, verify_csrf_request

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(
        __name__,
        template_folder="templates",
        static_folder="static",
    )
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)
    app.config.from_object(Config)
    app.config["MYSQL_URI"] = Config.get_mysql_uri()
    app.config["SQLITE_URI"] = Config.get_sqlite_uri()
    app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(
        seconds=Config.PERMANENT_SESSION_LIFETIME_SECONDS
    )

    if test_config:
        app.config.update(test_config)

    override_uri = app.config.get("SQLALCHEMY_DATABASE_URI")
    seed_on_init = app.config.get("SEED_DEMO_DATA", True)
    init_db(app, override_uri=override_uri, seed=seed_on_init)

    # Register blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(user_bp)
    app.register_blueprint(medicine_bp)
    app.register_blueprint(pharmacy_bp)
    app.register_blueprint(inventory_bp)
    app.register_blueprint(admin_bp)

    @app.before_request
    def _csrf_and_session_guard():
        csrf_response = verify_csrf_request()
        if csrf_response is not None:
            return csrf_response

    @app.teardown_appcontext
    def _shutdown_session(_exception=None):
        db_session.remove()

    @app.context_processor
    def _inject_template_globals():
        user = get_current_user()
        maps_enabled = Config.is_google_maps_enabled()
        return {
            "current_user": user,
            "csrf_token": get_csrf_token,
            "db_status": get_db_status(),
            "google_maps_enabled": maps_enabled,
            "google_maps_api_key": Config.GOOGLE_MAPS_API_KEY if maps_enabled else "",
        }

    @app.errorhandler(404)
    def _handle_404(_err):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Endpoint or resource not found."}), 404
        return (
            render_template(
                "info_page.html",
                page_title="Page Not Found (404)",
                page_subtitle="The requested page could not be located.",
                page_body="Use the navigation bar to return to MedFind Home or search for medicines.",
            ),
            404,
        )

    @app.errorhandler(500)
    def _handle_500(err):
        app.logger.exception("Unhandled server error: %s", err)
        db_session.rollback()
        if request.path.startswith("/api/"):
            return jsonify({"error": "An unexpected server error occurred."}), 500
        return (
            render_template(
                "info_page.html",
                page_title="Server Error (500)",
                page_subtitle="Something went wrong while processing your request.",
                page_body="Please refresh the page or try again shortly.",
            ),
            500,
        )

    @app.get("/health")
    def _health():
        return jsonify({"status": "ok", "db": get_db_status()["mode"]}), 200

    return app


app = (
    None
    if os.getenv("MEDFIND_TESTING_NO_AUTO_APP") == "1"
    else create_app()
)


if __name__ == "__main__":
    if app is None:
        app = create_app()
    port = int(os.getenv("PORT", "5000"))
    host = "0.0.0.0" if os.getenv("PORT") else "127.0.0.1"
    app.run(host=host, port=port, debug=Config.DEBUG)
