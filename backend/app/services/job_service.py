"""Job storage, URL import and match persistence."""

from __future__ import annotations

from ..extensions import db
from ..models import Job, JobMatch, Resume, Skill
from ..schemas.pydantic_models import MatchJobInput
from ..tools.job_search import fetch_job_url, search_permitted_jobs
from ..tools.match_calculator import parse_job_description
from ..utils.errors import ApiError
from . import agent_service
from .resume_service import get_resume, latest_ready_resume


def _profile_for(user_id: int, resume_id: int | None) -> tuple[dict, Resume]:
    resume = get_resume(user_id, resume_id) if resume_id else latest_ready_resume(user_id)
    if resume is None:
        raise ApiError("Upload and analyse a resume before matching jobs", 422)
    if resume.status != "ready" or not resume.analysis:
        raise ApiError("That resume has not finished analysing yet", 409)
    return resume.analysis, resume


def _fallback_profile(user_id: int) -> dict:
    """Build a minimal profile from the user's stored skills (no resume)."""
    skills = Skill.query.filter_by(user_id=user_id).all()
    if not skills:
        raise ApiError("Analyse a resume first so matches have real skills to compare", 422)
    return {
        "technical_skills": [skill.name for skill in skills],
        "soft_skills": [],
        "headline": "",
        "location": "",
        "total_experience_years": 0,
        "projects": [],
        "experience": [],
        "education": [],
        "resume_score": 0,
    }


def match_job(user_id: int, payload: MatchJobInput) -> tuple[Job, JobMatch, str]:
    profile, resume = _profile_for(user_id, payload.resume_id) if payload.resume_id else (None, None)
    if profile is None:
        try:
            profile, resume = _profile_for(user_id, None)
        except ApiError:
            profile = _fallback_profile(user_id)
            resume = latest_ready_resume(user_id)
            if resume is None:
                raise ApiError("Upload a resume before matching jobs", 422)

    if payload.job_id:
        job = Job.query.filter_by(id=payload.job_id, user_id=user_id).first()
        if job is None:
            raise ApiError("Job not found", 404)
    else:
        description = (payload.description or "").strip()
        labels = parse_job_description(description)
        job = Job(
            user_id=user_id,
            title=(payload.title or labels["title"] or "Untitled role")[:200],
            company=(payload.company or labels["company"] or "")[:200],
            location=(payload.location or labels["location"] or "")[:160],
            job_type=(payload.job_type or labels["job_type"] or "")[:40],
            description=description,
            url=(payload.url or "")[:600],
            source="manual",
            is_saved=False,
        )
        db.session.add(job)
        db.session.flush()

    result, mode = agent_service.match_job_to_profile(
        profile,
        job.description,
        title=job.title,
        company=job.company or "",
        location=job.location or "",
        job_type=job.job_type or "",
        job_location=job.location or "",
        user_id=user_id,
    )

    match = JobMatch(
        user_id=user_id,
        job_id=job.id,
        resume_id=resume.id,
        overall_score=result.overall_score,
        skill_score=result.skill_score,
        experience_score=result.experience_score,
        role_score=result.role_score,
        location_score=result.location_score,
        matched_skills=result.matched_skills,
        missing_skills=result.missing_skills,
        explanation=f"{result.explanation}\n\nScoring mode: {mode}.",
        recommendations=result.recommendations,
    )
    db.session.add(match)
    db.session.commit()
    return job, match, mode


def latest_matches(user_id: int) -> list[JobMatch]:
    """One most-recent match per job, best score first."""
    matches = (
        JobMatch.query.filter_by(user_id=user_id)
        .order_by(JobMatch.created_at.desc())
        .all()
    )
    seen: set[int] = set()
    latest: list[JobMatch] = []
    for match in matches:
        if match.job_id in seen:
            continue
        seen.add(match.job_id)
        latest.append(match)
    return sorted(latest, key=lambda item: item.overall_score or 0, reverse=True)


def list_jobs(user_id: int) -> list[dict]:
    matches = {match.job_id: match.to_dict() for match in latest_matches(user_id)}
    jobs = (
        Job.query.filter_by(user_id=user_id)
        .order_by(Job.created_at.desc())
        .all()
    )
    return [job.to_dict(latest_match=matches.get(job.id)) for job in jobs]


def save_job(user_id: int, payload) -> Job:
    existing = None
    if payload.url:
        existing = Job.query.filter_by(user_id=user_id, url=payload.url).first()
    if existing:
        existing.is_saved = True
        existing.title = payload.title
        existing.company = payload.company
        existing.location = payload.location
        existing.job_type = payload.job_type
        existing.description = payload.description
        existing.salary_range = payload.salary_range
        db.session.commit()
        return existing

    job = Job(
        user_id=user_id,
        title=payload.title,
        company=payload.company,
        location=payload.location,
        job_type=payload.job_type,
        description=payload.description,
        url=payload.url,
        salary_range=payload.salary_range,
        source=payload.source or "manual",
        is_saved=True,
    )
    db.session.add(job)
    db.session.commit()
    return job


def get_job(user_id: int, job_id: int) -> Job:
    job = Job.query.filter_by(id=job_id, user_id=user_id).first()
    if job is None:
        raise ApiError("Job not found", 404)
    return job


def delete_job(user_id: int, job_id: int) -> None:
    job = get_job(user_id, job_id)
    db.session.delete(job)
    db.session.commit()


def import_from_url(user_id: int, url: str) -> dict:
    data = fetch_job_url(url)
    job = Job(
        user_id=user_id,
        title=data["title"] or "Imported role",
        company=data["company"],
        location=data["location"],
        job_type=data["job_type"],
        description=data["description"],
        url=data["url"],
        source="url",
        is_saved=False,
    )
    db.session.add(job)
    db.session.commit()
    return {"job": job.to_dict(), "notice": data["notice"]}


def recommended(user_id: int, min_score: float = 0.0) -> list[dict]:
    recommendations = []
    for match in latest_matches(user_id):
        if (match.overall_score or 0) < min_score:
            continue
        job = Job.query.get(match.job_id)
        if job is None:
            continue
        recommendations.append(job.to_dict(latest_match=match.to_dict()))
    return recommendations


def search_jobs(query: str, location: str = "") -> dict:
    return search_permitted_jobs(query, location)
