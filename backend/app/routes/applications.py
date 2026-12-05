"""Application tracker CRUD with validated status transitions."""

from __future__ import annotations

from flask import Blueprint, g, jsonify, request

from ..extensions import db
from ..models import Application, Job
from ..schemas.pydantic_models import ApplicationInput, ApplicationUpdateInput
from ..schemas.validation import parse_body
from ..tools.application_tools import (
    application_stats,
    next_statuses,
    normalize_date,
    normalize_datetime,
    validate_status,
    validate_transition,
)
from ..utils.errors import ApiError
from ..utils.rate_limit import rate_limit
from ..utils.security import auth_required

bp = Blueprint("applications", __name__, url_prefix="/api/applications")

CONSEQUENTIAL = {"Offer", "Rejected"}


@bp.get("")
@auth_required
def list_applications():
    status = request.args.get("status")
    query = Application.query.filter_by(user_id=g.current_user.id)
    if status:
        query = query.filter(Application.status == validate_status(status))
    search = (request.args.get("q") or "").strip()
    if search:
        like = f"%{search}%"
        query = query.filter(
            db.or_(Application.company.ilike(like), Application.role.ilike(like))
        )
    applications = query.order_by(Application.updated_at.desc()).all()
    return jsonify(
        {
            "applications": [application.to_dict() for application in applications],
            "stats": application_stats(applications),
            "statuses": ["Saved", "Applied", "Assessment", "Interview", "Offer", "Rejected"],
        }
    )


@bp.get("/stats")
@auth_required
def stats():
    applications = Application.query.filter_by(user_id=g.current_user.id).all()
    return jsonify(application_stats(applications))


@bp.post("")
@auth_required
@rate_limit(limit=60, window=300)
def create_application():
    payload = parse_body(ApplicationInput)
    company, role = payload.company.strip(), payload.role.strip()
    if payload.job_id:
        job = Job.query.filter_by(id=payload.job_id, user_id=g.current_user.id).first()
        if job is None:
            raise ApiError("Job not found", 404)
        company = company or job.company or "Unknown company"
        role = role or job.title

    application = Application(
        user_id=g.current_user.id,
        job_id=payload.job_id,
        company=company,
        role=role,
        status=payload.status,
        location=payload.location,
        salary=payload.salary,
        applied_date=normalize_date(payload.applied_date),
        interview_date=normalize_datetime(payload.interview_date),
        follow_up_date=normalize_date(payload.follow_up_date),
        notes=payload.notes,
        source=payload.source,
    )
    db.session.add(application)
    db.session.commit()
    return jsonify({"application": application.to_dict()}), 201


@bp.patch("/<int:application_id>")
@auth_required
def update_application(application_id: int):
    application = Application.query.filter_by(
        id=application_id, user_id=g.current_user.id
    ).first()
    if application is None:
        raise ApiError("Application not found", 404)

    payload = parse_body(ApplicationUpdateInput)
    changes = payload.model_dump(exclude_unset=True)

    if "status" in changes and changes["status"] != application.status:
        new_status = validate_transition(application.status, changes["status"])
        if new_status in CONSEQUENTIAL and request.args.get("confirm") != "true":
            raise ApiError(
                f"Changing status to {new_status} needs confirmation. "
                "Repeat with ?confirm=true after the user approves.",
                428,
            )
        application.status = new_status

    for field in ("company", "role", "location", "salary", "notes", "source"):
        if field in changes and changes[field] is not None:
            setattr(application, field, changes[field])

    if "applied_date" in changes:
        application.applied_date = normalize_date(changes["applied_date"])
    if "interview_date" in changes:
        application.interview_date = normalize_datetime(changes["interview_date"])
    if "follow_up_date" in changes:
        application.follow_up_date = normalize_date(changes["follow_up_date"])

    db.session.commit()
    return jsonify(
        {
            "application": application.to_dict(),
            "next_statuses": next_statuses(application.status),
        }
    )


@bp.delete("/<int:application_id>")
@auth_required
def delete_application(application_id: int):
    application = Application.query.filter_by(
        id=application_id, user_id=g.current_user.id
    ).first()
    if application is None:
        raise ApiError("Application not found", 404)
    if request.args.get("confirm") != "true":
        raise ApiError("Deleting an application needs confirmation (?confirm=true)", 428)
    db.session.delete(application)
    db.session.commit()
    return jsonify({"message": "Application deleted"})


@bp.get("/<int:application_id>/transitions")
@auth_required
def transitions(application_id: int):
    application = Application.query.filter_by(
        id=application_id, user_id=g.current_user.id
    ).first()
    if application is None:
        raise ApiError("Application not found", 404)
    return jsonify({"current": application.status, "next": next_statuses(application.status)})
