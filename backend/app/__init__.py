"""CareerPilot AI Flask application factory."""

from __future__ import annotations

import logging
import os

from flask import Flask, jsonify

from .config import get_config
from .extensions import cors, db
from .routes import register_blueprints
from .utils.errors import register_error_handlers

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)


def create_app(config_name: str | None = None, overrides: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config.from_object(get_config(config_name))
    if overrides:
        app.config.update(overrides)

    if app.config["SECRET_KEY"] == "dev-only-change-me" and not app.debug:
        raise RuntimeError("Set SECRET_KEY before running outside development.")

    app.config["MAX_CONTENT_LENGTH"] = app.config["MAX_UPLOAD_BYTES"] + 1024 * 1024

    db.init_app(app)
    cors.init_app(
        app,
        resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}},
        supports_credentials=False,
        allow_headers=["Content-Type", "Authorization"],
        methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
    )
    register_error_handlers(app)
    register_blueprints(app)

    @app.get("/api/health")
    def health():
        from .agents.career_team.common import adk_available

        return jsonify(
            {
                "status": "ok",
                "service": "CareerPilot AI",
                "agents": "gemini+adk" if adk_available() else "deterministic",
            }
        )

    @app.after_request
    def security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        if response.mimetype == "application/json":
            response.headers.setdefault("Cache-Control", "no-store")
        return response

    with app.app_context():
        from . import models  # noqa: F401  (register models with metadata)

        os.makedirs(app.config["UPLOAD_DIR"], exist_ok=True)
        if app.config.get("AUTO_CREATE_DB", True) and app.config[
            "SQLALCHEMY_DATABASE_URI"
        ].startswith("sqlite"):
            # SQLite dev convenience. PostgreSQL deployments use Alembic.
            db.create_all()

    @app.cli.command("seed-demo")
    def seed_demo_command():
        """Create a demo account with a resume, matches, roadmap and applications."""
        from scripts.seed_demo import seed_demo

        summary = seed_demo()
        print(summary)

    return app
