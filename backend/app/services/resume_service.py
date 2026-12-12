"""Resume upload, parsing, AI analysis and deletion."""

from __future__ import annotations

import logging
import threading

from flask import current_app

from ..extensions import db
from ..models import Resume, Skill, User
from ..tools.resume_parser import extract_text
from ..tools.skill_data import canonical_skill, skill_category
from ..utils import progress
from ..utils.errors import ApiError
from ..utils.storage import delete_file, save_resume_file
from . import agent_service

logger = logging.getLogger(__name__)


def create_resume(user: User, file) -> Resume:
    """Validate, store privately and extract text (fast, synchronous part)."""
    path, stored_name = save_resume_file(file, user.id)
    try:
        text = extract_text(path)
    except ApiError:
        delete_file(path)
        raise
    except Exception:
        delete_file(path)
        raise ApiError("Could not read that resume", 400)

    resume = Resume(
        user_id=user.id,
        original_filename=(file.filename or "resume")[:255],
        stored_filename=stored_name,
        storage_path=path,
        file_type=path.rsplit(".", 1)[-1].lower(),
        file_size=file.content_length or 0,
        raw_text=text,
        status="pending",
        is_primary=True,  # newest upload becomes the active resume
    )
    for other in Resume.query.filter_by(user_id=user.id).all():
        other.is_primary = False
    db.session.add(resume)
    db.session.commit()
    return resume


def analyze_resume_record(resume: Resume, user_id: int) -> dict:
    """Run extraction + agents and persist the analysis (idempotent)."""
    if not resume.raw_text:
        raise ApiError("Resume has no extracted text", 422)

    resume.status = "processing"
    resume.error_message = None
    db.session.commit()

    outcome = agent_service.analyze_resume(resume.raw_text, user_id=user_id)
    profile = outcome["profile"]
    resume.analysis = {
        **profile,
        "analysis_mode": outcome["mode"],
        "designation": "resume_analyst",
    }
    resume.resume_score = int(profile.get("resume_score") or 0)
    resume.status = "ready"
    db.session.commit()

    if resume.is_primary:
        sync_user_skills(user_id, profile)
    return profile


def sync_user_skills(user_id: int, profile: dict | None) -> None:
    """Make resume-sourced skills match the active resume exactly.

    Skills the user added manually (source != "resume") are kept. Resume-sourced
    skills that are not in the active resume any more are removed, so the
    skill gap reflects the resume that was uploaded last.
    """
    profile = profile or {}
    names = list(profile.get("technical_skills") or []) + list(profile.get("soft_skills") or [])
    wanted = {}
    for name in names:
        canonical = canonical_skill(name)
        if canonical:
            wanted.setdefault(canonical.lower(), canonical)

    existing = {
        skill.canonical_name.lower(): skill
        for skill in Skill.query.filter_by(user_id=user_id).all()
    }
    for key, skill in existing.items():
        if skill.source == "resume" and key not in wanted:
            db.session.delete(skill)
    for key, canonical in wanted.items():
        if key in existing:
            continue
        db.session.add(
            Skill(
                user_id=user_id,
                name=canonical,
                canonical_name=canonical,
                category=skill_category(canonical),
                proficiency=3,
                source="resume",
            )
        )
    db.session.commit()


def launch_analysis(app, resume_id: int, user_id: int, task_id: str) -> None:
    """Run analysis in a background thread, publishing SSE progress."""

    def worker() -> None:
        with app.app_context():
            resume = db.session.get(Resume, resume_id)
            try:
                progress.publish(task_id, 10, "Reading resume text")
                if resume is None:
                    raise ApiError("Resume not found", 404)
                progress.publish(task_id, 35, "Resume Analyst extracting profile")
                profile = analyze_resume_record(resume, user_id)
                progress.publish(task_id, 85, "Saving analysis and skills")
                progress.publish(
                    task_id,
                    100,
                    f"Analysis ready - score {profile.get('resume_score', 0)}/100",
                    status="done",
                )
            except Exception as exc:  # noqa: BLE001 - worker must not crash the server
                logger.exception("Resume analysis failed")
                db.session.rollback()
                if resume is not None:
                    resume.status = "failed"
                    resume.error_message = str(getattr(exc, "message", exc))[:500]
                    db.session.commit()
                progress.publish(task_id, 100, "Analysis failed", status="failed")

    thread = threading.Thread(target=worker, daemon=True, name=f"resume-{resume_id}")
    thread.start()


def get_resume(user_id: int, resume_id: int) -> Resume:
    resume = Resume.query.filter_by(id=resume_id, user_id=user_id).first()
    if resume is None:
        raise ApiError("Resume not found", 404)
    return resume


def latest_resume(user_id: int) -> Resume | None:
    return (
        Resume.query.filter_by(user_id=user_id)
        .order_by(Resume.is_primary.desc(), Resume.created_at.desc())
        .first()
    )


def latest_ready_resume(user_id: int) -> Resume | None:
    return (
        Resume.query.filter_by(user_id=user_id, status="ready")
        .order_by(Resume.is_primary.desc(), Resume.created_at.desc())
        .first()
    )


def list_resumes(user_id: int) -> list[Resume]:
    return Resume.query.filter_by(user_id=user_id).order_by(Resume.created_at.desc()).all()


def delete_resume(user_id: int, resume_id: int) -> None:
    resume = get_resume(user_id, resume_id)
    path = resume.storage_path
    was_primary = resume.is_primary
    db.session.delete(resume)
    db.session.commit()
    delete_file(path)
    if was_primary:
        successor = (
            Resume.query.filter_by(user_id=user_id, status="ready")
            .order_by(Resume.created_at.desc())
            .first()
        )
        if successor is not None:
            successor.is_primary = True
            db.session.commit()
        sync_user_skills(user_id, successor.analysis if successor else None)


def set_primary(user_id: int, resume_id: int) -> Resume:
    resume = get_resume(user_id, resume_id)
    for other in Resume.query.filter_by(user_id=user_id).all():
        other.is_primary = other.id == resume.id
    db.session.commit()
    if resume.status == "ready" and resume.analysis:
        sync_user_skills(user_id, resume.analysis)
    return resume


def analyze_now(user_id: int, resume_id: int) -> dict:
    """Synchronous analysis (used by tests and admin repair)."""
    resume = get_resume(user_id, resume_id)
    return analyze_resume_record(resume, user_id)


def progress_app() -> None:
    """Placeholder to keep current_app imported for type checkers."""
    return current_app.name
