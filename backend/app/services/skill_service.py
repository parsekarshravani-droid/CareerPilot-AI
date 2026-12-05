"""Skill-gap analysis and roadmap persistence."""

from __future__ import annotations

from datetime import datetime, timezone

from ..extensions import db
from ..models import LearningRoadmap, LearningTask, Resume, Skill
from ..tools.resume_heuristics import profile_skills
from ..utils.errors import ApiError
from . import agent_service


def _candidate_skills(user_id: int, resume: Resume | None) -> list[str]:
    if resume is not None and resume.analysis:
        return profile_skills(resume.analysis)
    return [skill.name for skill in Skill.query.filter_by(user_id=user_id).all()]


def analyze(user_id: int, target_role: str, resume_id: int | None = None, weeks: int = 4) -> LearningRoadmap:
    resume = None
    if resume_id:
        resume = Resume.query.filter_by(id=resume_id, user_id=user_id).first()
        if resume is None:
            raise ApiError("Resume not found", 404)

    skills = _candidate_skills(user_id, resume)
    report, mode = agent_service.build_skill_gap(skills, target_role, weeks, user_id=user_id)

    roadmap = LearningRoadmap(
        user_id=user_id,
        resume_id=resume.id if resume else None,
        target_role=target_role,
        total_weeks=max(len(report.weeks), 1),
        focus_skills=report.missing_skills[:6],
        summary=f"{report.summary}\n\nAnalysis mode: {mode}. Readiness: {report.readiness_score:.0f}%.",
    )
    db.session.add(roadmap)
    db.session.flush()

    for week in report.weeks:
        for index, task in enumerate(week.tasks):
            db.session.add(
                LearningTask(
                    roadmap_id=roadmap.id,
                    week=week.week,
                    order_index=index,
                    title=task.title[:200],
                    description=task.description,
                    skill=task.skill[:80],
                    resource_title=task.resource_title[:200],
                    resource_url=task.resource_url[:600],
                    estimated_hours=task.estimated_hours,
                )
            )
    db.session.commit()
    return roadmap


def latest(user_id: int) -> LearningRoadmap | None:
    return (
        LearningRoadmap.query.filter_by(user_id=user_id)
        .order_by(LearningRoadmap.created_at.desc())
        .first()
    )


def get(user_id: int, roadmap_id: int) -> LearningRoadmap:
    roadmap = LearningRoadmap.query.filter_by(id=roadmap_id, user_id=user_id).first()
    if roadmap is None:
        raise ApiError("Roadmap not found", 404)
    return roadmap


def toggle_task(user_id: int, task_id: int, completed: bool | None = None) -> LearningTask:
    task = LearningTask.query.get(task_id)
    if task is None or task.roadmap.user_id != user_id:
        raise ApiError("Task not found", 404)
    task.completed = (not task.completed) if completed is None else bool(completed)
    task.completed_at = datetime.now(timezone.utc) if task.completed else None
    db.session.commit()
    return task


def readiness_for_role(user_id: int, target_role: str) -> dict:
    from ..tools.skill_data import required_skills_for_role, infer_role

    skills = {skill.name.lower() for skill in Skill.query.filter_by(user_id=user_id).all()}
    if not skills:
        # Fall back to the latest analysed resume (e.g. rows seeded before sync).
        resume = (
            Resume.query.filter_by(user_id=user_id, status="ready")
            .order_by(Resume.created_at.desc())
            .first()
        )
        if resume and resume.analysis:
            skills = {
                str(skill).lower()
                for skill in (resume.analysis.get("technical_skills") or [])
                + (resume.analysis.get("soft_skills") or [])
            }
    required = required_skills_for_role(target_role)
    matched = [skill for skill in required if skill.lower() in skills]
    missing = [skill for skill in required if skill.lower() not in skills]
    return {
        "target_role": target_role,
        "role_key": infer_role(target_role),
        "required": required,
        "matched": matched,
        "missing": missing,
        "readiness": round(len(matched) / len(required) * 100, 1) if required else 0.0,
    }
