"""Dashboard and coordinator endpoints."""

from __future__ import annotations

from flask import Blueprint, g, jsonify, request
from sqlalchemy import desc

from ..models import AgentLog
from ..schemas.pydantic_models import ChatInput
from ..schemas.validation import parse_body
from ..services import agent_service, dashboard_service
from ..services.user_context import build_context
from ..utils.rate_limit import rate_limit
from ..utils.security import auth_required

bp = Blueprint("insights", __name__, url_prefix="/api")


@bp.get("/dashboard")
@auth_required
def dashboard():
    return jsonify(dashboard_service.build_dashboard(g.current_user.id))


@bp.post("/agents/chat")
@auth_required
@rate_limit(limit=20, window=300)
def chat():
    payload = parse_body(ChatInput)
    context = build_context(
        g.current_user.id, target_role=g.current_user.target_role
    )
    result = agent_service.coordinate(payload.message, context, user_id=g.current_user.id)
    if result.get("mode") == "deterministic":
        agent_service.log_agent(
            g.current_user.id, "career_coordinator", "coordinate", mode="deterministic"
        )
    result["context"] = {
        "target_role": context.get("target_role"),
        "top_match": context.get("top_match"),
        "missing_skills": context.get("missing_skills"),
    }
    return jsonify(result)


@bp.get("/agents/logs")
@auth_required
def logs():
    try:
        limit = min(max(int(request.args.get("limit", 20)), 1), 100)
    except ValueError:
        limit = 20
    rows = (
        AgentLog.query.filter_by(user_id=g.current_user.id)
        .order_by(desc(AgentLog.created_at))
        .limit(limit)
        .all()
    )
    return jsonify({"logs": [row.to_dict() for row in rows]})
