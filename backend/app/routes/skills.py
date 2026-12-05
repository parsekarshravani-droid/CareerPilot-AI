"""Skill gap analysis and roadmap endpoints."""

from __future__ import annotations

from flask import Blueprint, g, jsonify, request

from ..schemas.pydantic_models import SkillAnalyzeInput
from ..schemas.validation import parse_body
from ..services import skill_service
from ..utils.errors import ApiError
from ..utils.rate_limit import rate_limit
from ..utils.security import auth_required

bp = Blueprint("skills", __name__, url_prefix="/api/skills")


@bp.post("/analyze")
@auth_required
@rate_limit(limit=20, window=300)
def analyze():
    payload = parse_body(SkillAnalyzeInput)
    roadmap = skill_service.analyze(
        g.current_user.id, payload.target_role, payload.resume_id, payload.weeks
    )
    return jsonify({"roadmap": roadmap.to_dict()}), 201


@bp.get("/roadmap")
@auth_required
def roadmap():
    latest = skill_service.latest(g.current_user.id)
    if latest is None:
        return jsonify({"roadmap": None})
    return jsonify({"roadmap": latest.to_dict()})


@bp.get("/readiness")
@auth_required
def readiness():
    role = (request.args.get("role") or g.current_user.target_role or "").strip()
    if not role:
        raise ApiError("Provide a target role (role) or set one in your profile", 422)
    return jsonify(skill_service.readiness_for_role(g.current_user.id, role))


@bp.patch("/tasks/<int:task_id>")
@auth_required
def toggle_task(task_id: int):
    body = request.get_json(silent=True) or {}
    completed = body.get("completed")
    if completed is not None and not isinstance(completed, bool):
        raise ApiError("completed must be a boolean", 422)
    task = skill_service.toggle_task(g.current_user.id, task_id, completed)
    return jsonify({"task": task.to_dict(), "progress": task.roadmap.progress()})
