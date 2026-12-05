"""WSGI entry point: ``flask --app app.main run`` or ``gunicorn app.main:app``."""

from __future__ import annotations

import os

from app import create_app

app = create_app(os.getenv("FLASK_ENV", "development"))

if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.getenv("PORT", "5000")),
        debug=bool(app.config.get("DEBUG")),
    )
