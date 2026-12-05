"""Build the factual context handed to the Career Coordinator."""

from __future__ import annotations

from ..models import Application, Job, JobMatch, LearningRoadmap
from ..models import Resume
from ..tools.application_tools import application_stats
from ..tools.skill_data import required_skills_for_role


def build_context(user_id: int, target_role: str | None = None) -> dict:
    resume = (
        Resume.query.filter_by(user_id=user_id, status="ready")
        .order_by(Resume.created_at.desc())
        .first()
    )
    profile = (resume.analysis or {}) if resume else {}
    role = target_role or profile.get("headline") or "Software Engineer"

    top_match = None
    best = (
        JobMatch.query.filter_by(user_id=user_id)
        .order_by(JobMatch.overall_score.desc())
        .first()
    )
    if best:
        job = Job.query.get(best.job_id)
        if job:
            top_match = {
                "id": job.id,
                "title": job.title,
                "company": job.company,
                "overall_score": best.overall_score,
                "missing_skills": best.missing_skills or [],
            }

    roadmap = (
        LearningRoadmap.query.filter_by(user_id=user_id)
        .order_by(LearningRoadmap.created_at.desc())
        .first()
    )
    missing_skills = (roadmap.focus_skills if roadmap else None) or required_skills_for_role(role)
    applications = Application.query.filter_by(user_id=user_id).all()

    return {
        "target_role": role,
        "profile": profile,
        "top_match": top_match,
        "missing_skills": (missing_skills or [])[:6],
        "application_stats": application_stats(applications),
    }
