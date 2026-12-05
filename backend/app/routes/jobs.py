"""Job matching, saved jobs and permitted job import."""

from __future__ import annotations

from flask import Blueprint, g, jsonify, request

from ..schemas.pydantic_models import ImportJobUrlInput, MatchJobInput, SaveJobInput
from ..schemas.validation import parse_body
from ..services import job_service
from ..utils.errors import ApiError
from ..utils.rate_limit import rate_limit
from ..utils.security import auth_required

bp = Blueprint("jobs", __name__, url_prefix="/api/jobs")


@bp.post("/match")
@auth_required
@rate_limit(limit=30, window=300)
def match():
    payload = parse_body(MatchJobInput)
    job, match_record, mode = job_service.match_job(g.current_user.id, payload)
    return jsonify(
        {
            "job": job.to_dict(latest_match=match_record.to_dict()),
            "match": match_record.to_dict(),
            "mode": mode,
        }
    )


@bp.get("")
@auth_required
def list_jobs():
    return jsonify({"jobs": job_service.list_jobs(g.current_user.id)})


@bp.get("/recommended")
@auth_required
def recommended():
    try:
        min_score = float(request.args.get("min_score", 0))
    except ValueError:
        raise ApiError("min_score must be a number", 422)
    return jsonify(
        {"jobs": job_service.recommended(g.current_user.id, max(0.0, min(min_score, 100.0)))}
    )


@bp.post("/save")
@auth_required
def save():
    payload = parse_body(SaveJobInput)
    job = job_service.save_job(g.current_user.id, payload)
    return jsonify({"job": job.to_dict()}), 201


@bp.post("/<int:job_id>/save")
@auth_required
def save_existing(job_id: int):
    """Bookmark a job that was already created by matching."""
    job = job_service.get_job(g.current_user.id, job_id)
    job.is_saved = True
    from ..extensions import db

    db.session.commit()
    return jsonify({"job": job.to_dict()})


@bp.post("/import-url")
@auth_required
@rate_limit(limit=10, window=300)
def import_url():
    payload = parse_body(ImportJobUrlInput)
    result = job_service.import_from_url(g.current_user.id, payload.url)
    return jsonify(result), 201


@bp.get("/search")
@auth_required
@rate_limit(limit=20, window=300)
def search():
    query = (request.args.get("q") or "").strip()
    if len(query) < 2:
        raise ApiError("Provide a search query (q)", 422)
    return jsonify(job_service.search_jobs(query, request.args.get("location", "")))


@bp.delete("/<int:job_id>")
@auth_required
def delete_job(job_id: int):
    job_service.delete_job(g.current_user.id, job_id)
    return jsonify({"message": "Job deleted"})
