"""Resume upload, analysis, primary selection and deletion."""

from __future__ import annotations

from flask import Blueprint, current_app, g, jsonify, request

from ..services import resume_service
from ..utils import progress
from ..utils.errors import ApiError
from ..utils.rate_limit import rate_limit
from ..utils.security import auth_required

bp = Blueprint("resume", __name__, url_prefix="/api/resume")


@bp.post("/upload")
@auth_required
@rate_limit(limit=10, window=300)
def upload():
    file = request.files.get("file")
    if file is None:
        raise ApiError("Attach a PDF or DOCX file in the 'file' field", 400)

    user = g.current_user
    resume = resume_service.create_resume(user, file)
    task_id = progress.create_task(user.id)
    resume_service.launch_analysis(
        current_app._get_current_object(), resume.id, user.id, task_id
    )
    return (
        jsonify(
            {
                "resume": resume.to_dict(include_analysis=False),
                "task_id": task_id,
                "events_url": f"/api/events/{task_id}",
            }
        ),
        202,
    )


@bp.get("/analysis")
@auth_required
def analysis():
    resumes = resume_service.list_resumes(g.current_user.id)
    latest = resume_service.latest_resume(g.current_user.id)
    return jsonify(
        {
            "resumes": [resume.to_dict(include_analysis=False) for resume in resumes],
            "latest": latest.to_dict() if latest else None,
        }
    )


@bp.get("/<int:resume_id>")
@auth_required
def resume_detail(resume_id: int):
    resume = resume_service.get_resume(g.current_user.id, resume_id)
    return jsonify({"resume": resume.to_dict()})


@bp.post("/<int:resume_id>/reanalyze")
@auth_required
@rate_limit(limit=5, window=300)
def reanalyze(resume_id: int):
    resume = resume_service.get_resume(g.current_user.id, resume_id)
    task_id = progress.create_task(g.current_user.id)
    progress.publish(task_id, 5, "Re-queued for analysis")
    resume_service.launch_analysis(
        current_app._get_current_object(), resume.id, g.current_user.id, task_id
    )
    return jsonify({"task_id": task_id, "events_url": f"/api/events/{task_id}"}), 202


@bp.post("/<int:resume_id>/primary")
@auth_required
def make_primary(resume_id: int):
    resume = resume_service.set_primary(g.current_user.id, resume_id)
    return jsonify({"resume": resume.to_dict(include_analysis=False)})


@bp.delete("/<int:resume_id>")
@auth_required
def delete_resume(resume_id: int):
    resume_service.delete_resume(g.current_user.id, resume_id)
    return jsonify({"message": "Resume deleted"})
