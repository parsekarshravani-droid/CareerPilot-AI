"""Aggregated dashboard data for the signed-in user."""

from __future__ import annotations

from sqlalchemy import func

from ..extensions import db
from ..models import (
    AgentLog,
    Application,
    InterviewSession,
    Job,
    JobMatch,
    LearningRoadmap,
    Resume,
    Skill,
)
from ..tools.application_tools import application_stats


def build_dashboard(user_id: int) -> dict:
    applications = (
        Application.query.filter_by(user_id=user_id)
        .order_by(Application.updated_at.desc())
        .all()
    )
    stats = application_stats(applications)

    latest_resume = (
        Resume.query.filter_by(user_id=user_id, status="ready")
        .order_by(Resume.created_at.desc())
        .first()
    )
    average_match = (
        db.session.query(func.avg(JobMatch.overall_score))
        .filter(JobMatch.user_id == user_id)
        .scalar()
    )
    roadmap = (
        LearningRoadmap.query.filter_by(user_id=user_id)
        .order_by(LearningRoadmap.created_at.desc())
        .first()
    )
    roadmap_progress = roadmap.progress() if roadmap else {"completed": 0, "total": 0, "percent": 0}

    interviews = (
        InterviewSession.query.filter_by(user_id=user_id)
        .order_by(InterviewSession.created_at.desc())
        .limit(5)
        .all()
    )
    scored_sessions = [session for session in interviews if session.overall_score is not None]
    interview_average = (
        round(sum(session.overall_score for session in scored_sessions) / len(scored_sessions), 1)
        if scored_sessions
        else 0.0
    )

    top_jobs = (
        db.session.query(JobMatch, Job)
        .join(Job, Job.id == JobMatch.job_id)
        .filter(JobMatch.user_id == user_id)
        .order_by(JobMatch.overall_score.desc(), JobMatch.created_at.desc())
        .limit(20)
        .all()
    )
    seen: set[int] = set()
    recommended = []
    for match, job in top_jobs:
        if job.id in seen:
            continue
        seen.add(job.id)
        recommended.append(job.to_dict(latest_match=match.to_dict()))
        if len(recommended) == 4:
            break

    logs = (
        AgentLog.query.filter_by(user_id=user_id)
        .order_by(AgentLog.created_at.desc())
        .limit(8)
        .all()
    )

    return {
        "stats": {
            "applications": stats["total"],
            "saved_jobs": Job.query.filter_by(user_id=user_id, is_saved=True).count(),
            "upcoming_interviews": len(stats["upcoming_interviews"]),
            "resume_score": latest_resume.resume_score if latest_resume else None,
            "average_match": round(float(average_match), 1) if average_match is not None else None,
            "skills_tracked": Skill.query.filter_by(user_id=user_id).count(),
            "interview_average": interview_average,
        },
        "pipeline": stats["by_status"],
        "rates": {
            "response_rate": stats["response_rate"],
            "interview_rate": stats["interview_rate"],
            "offer_rate": stats["offer_rate"],
        },
        "roadmap": {
            "target_role": roadmap.target_role if roadmap else None,
            "progress": roadmap_progress,
            "focus_skills": (roadmap.focus_skills or []) if roadmap else [],
        },
        "upcoming_interviews": stats["upcoming_interviews"],
        "follow_ups": stats["follow_ups"],
        "recommended_jobs": recommended,
        "recent_interviews": [session.to_dict(include_questions=False) for session in interviews],
        "recent_activity": [log.to_dict() for log in logs],
        "latest_resume": latest_resume.to_dict(include_analysis=False) if latest_resume else None,
    }
