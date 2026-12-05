"""Blueprint registration."""

from __future__ import annotations

from flask import Flask

from . import applications, auth, events, insights, interview, jobs, resume, skills


def register_blueprints(app: Flask) -> None:
    for module in (auth, resume, jobs, skills, interview, applications, insights, events):
        app.register_blueprint(module.bp)
