"""Interactive mock interview endpoints."""

from __future__ import annotations

from flask import Blueprint, g, jsonify

from ..schemas.pydantic_models import InterviewAnswerInput, InterviewStartInput
from ..schemas.validation import parse_body
from ..services import interview_service
from ..utils.rate_limit import rate_limit
from ..utils.security import auth_required

bp = Blueprint("interview", __name__, url_prefix="/api/interview")


@bp.post("/start")
@auth_required
@rate_limit(limit=20, window=300)
def start():
    payload = parse_body(InterviewStartInput)
    session, mode = interview_service.start(g.current_user, payload)
    return jsonify({"session": session.to_dict(), "mode": mode}), 201


@bp.post("/answer")
@auth_required
@rate_limit(limit=120, window=300)
def answer():
    payload = parse_body(InterviewAnswerInput)
    question, session = interview_service.answer(
        g.current_user.id, payload.question_id, payload.answer
    )
    return jsonify({"question": question.to_dict(), "session": session.to_dict()})


@bp.get("/history")
@auth_required
def history():
    sessions = interview_service.history(g.current_user.id)
    return jsonify(
        {"sessions": [session.to_dict(include_questions=False) for session in sessions]}
    )


@bp.get("/<int:session_id>")
@auth_required
def detail(session_id: int):
    session = interview_service.get_session(g.current_user.id, session_id)
    return jsonify({"session": session.to_dict()})
