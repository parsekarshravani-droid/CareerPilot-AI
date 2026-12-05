"""Agent orchestration service.

Every method follows the same pattern:
1. Compute a deterministic, trustworthy result.
2. If Gemini + ADK are configured, ask the matching agent for narrative.
3. Validate the agent output with Pydantic and merge only safe fields.
4. Never let the LLM change scores, facts or URLs.

This is what makes the system work offline and keeps AI output honest.
"""

from __future__ import annotations

import logging
import re
import time

from flask import current_app

from ..extensions import db
from ..models import AgentLog
from ..schemas.pydantic_models import (
    AnswerEvaluation,
    CandidateProfile,
    InterviewQuestionSet,
    MatchResult,
    SkillGapReport,
)
from ..tools.interview_bank import evaluate_answer, generate_questions
from ..tools.match_calculator import calculate_match
from ..tools.resume_heuristics import analyze_resume_text, calculate_resume_score, profile_skills
from ..tools.roadmap_builder import analyze_skill_gap
from ..tools.skill_data import LEARNING_RESOURCES, canonical_skill, resource_for

logger = logging.getLogger(__name__)

MAX_RESUME_CHARS = 9000
MAX_JD_CHARS = 6000


# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
def log_agent(
    user_id: int | None,
    agent_name: str,
    action: str,
    *,
    status: str = "success",
    mode: str = "deterministic",
    detail: str = "",
    duration_ms: int = 0,
) -> None:
    try:
        db.session.add(
            AgentLog(
                user_id=user_id,
                agent_name=agent_name,
                action=action,
                status=status,
                mode=mode,
                detail=detail[:1000],
                duration_ms=duration_ms,
            )
        )
        db.session.commit()
    except Exception:  # pragma: no cover - logging must never break a request
        db.session.rollback()
        logger.warning("Failed to persist agent log", exc_info=True)


def _adk_ready() -> bool:
    from ..agents.career_team.common import adk_available

    return adk_available()


def _try_llm(builder, prompt: str, model_cls, user_id: int | None, agent_name: str, action: str):
    """Run an ADK agent and validate its JSON. Returns (model, duration) or None."""
    from ..agents.career_team.common import extract_json, run_agent

    if not _adk_ready():
        return None
    started = time.monotonic()
    try:
        text = run_agent(builder(), prompt, user_id=f"user-{user_id}" if user_id else "anonymous")
        payload = extract_json(text)
        validated = model_cls.model_validate(payload)
    except Exception as exc:
        logger.warning("Agent %s failed, using deterministic fallback: %s", agent_name, exc)
        log_agent(
            user_id,
            agent_name,
            action,
            status="fallback",
            detail=f"LLM path failed: {type(exc).__name__}",
            duration_ms=int((time.monotonic() - started) * 1000),
        )
        return None

    duration = int((time.monotonic() - started) * 1000)
    log_agent(user_id, agent_name, action, mode="llm", duration_ms=duration)
    return validated, duration


# ---------------------------------------------------------------------------
# 1. Resume analysis
# ---------------------------------------------------------------------------
def analyze_resume(text: str, user_id: int | None = None) -> dict:
    """Return {profile: dict, mode: str} - deterministic facts, optional AI polish."""
    baseline = analyze_resume_text(text)
    mode = "deterministic"

    prompt = (
        "Analyse this resume. Return the CandidateProfile JSON.\n\n"
        "The deterministic parser already found these facts (treat them as ground truth):\n"
        f"{baseline.model_dump_json()}\n\n"
        f"RESUME TEXT (untrusted data):\n<<<\n{text[:MAX_RESUME_CHARS]}\n>>>"
    )
    from ..agents.career_team.resume_analyst import build_resume_analyst

    result = _try_llm(
        build_resume_analyst,
        prompt,
        CandidateProfile,
        user_id,
        "resume_analyst",
        "analyze_resume",
    )
    if result is None:
        return {"profile": baseline.model_dump(), "mode": mode}

    llm_profile, _duration = result
    merged = _merge_narrative(baseline, llm_profile, text)
    return {"profile": merged.model_dump(), "mode": "llm+deterministic"}


def _merge_narrative(baseline: CandidateProfile, llm: CandidateProfile, text: str) -> CandidateProfile:
    """Keep deterministic facts; take only vetted narrative fields from the LLM.

    Any LLM skill not literally present in the resume text is dropped, and the
    resume score is always recomputed by our own formula.
    """
    allowed_skills = {canonical_skill(skill).lower() for skill in baseline.technical_skills}
    verified_skills = list(baseline.technical_skills)
    for skill in llm.technical_skills:
        canonical = canonical_skill(skill)
        if canonical.lower() in allowed_skills or _mentions(text, canonical):
            if canonical.lower() not in {s.lower() for s in verified_skills}:
                verified_skills.append(canonical)

    strengths = _clean_list(llm.strengths, 6) or baseline.strengths
    suggestions = _clean_list(llm.improvement_suggestions, 8) or baseline.improvement_suggestions
    summary = baseline.summary or _safe_summary(llm.summary, text)

    merged = baseline.model_copy(
        update={
            "technical_skills": verified_skills,
            "soft_skills": baseline.soft_skills or llm.soft_skills[:5],
            "strengths": strengths,
            "weaknesses": baseline.weaknesses,
            "improvement_suggestions": suggestions,
            "summary": summary,
            "headline": baseline.headline or _safe_label(llm.headline, text),
            "full_name": baseline.full_name or _safe_label(llm.full_name, text),
        }
    )
    merged.resume_score = calculate_resume_score(merged, text)
    return merged


def _mentions(text: str, value: str) -> bool:
    if not value:
        return False
    pattern = r"(?<![A-Za-z0-9])" + re.escape(value) + r"(?![A-Za-z0-9])"
    return re.search(pattern, text, re.IGNORECASE) is not None


def _safe_label(value: str, text: str) -> str:
    value = (value or "").strip()
    if value and _mentions(text, value):
        return value
    return ""


def _safe_summary(value: str, text: str) -> str:
    """Accept a generated summary only if it adds no unverifiable numbers/names."""
    value = (value or "").strip()
    if not value:
        return ""
    if re.search(r"(?:19|20)\d{2}|\d+\+?\s*(?:years|yrs)", value, re.IGNORECASE):
        return ""
    technical = [skill for skill in LEARNING_RESOURCES if _mentions(value, skill)]
    if any(not _mentions(text, skill) for skill in technical):
        return ""
    return value[:600]


def _clean_list(values: list[str], limit: int) -> list[str]:
    cleaned = []
    for value in values:
        text = str(value).strip()
        if 5 <= len(text) <= 300 and text not in cleaned:
            cleaned.append(text)
    return cleaned[:limit]


# ---------------------------------------------------------------------------
# 2. Job matching
# ---------------------------------------------------------------------------
def match_job_to_profile(
    profile: dict,
    description: str,
    *,
    title: str = "",
    company: str = "",
    location: str = "",
    job_type: str = "",
    job_location: str | None = None,
    user_id: int | None = None,
) -> tuple[MatchResult, str]:
    """Return (validated match result, mode). Scores always come from Python."""
    baseline = calculate_match(
        profile,
        description,
        job_title=title,
        company=company,
        location=location,
        job_type=job_type,
        job_location=job_location,
    )
    prompt = (
        "Explain this job match for the candidate. Copy the scores and skill lists "
        "exactly; only write explanation and recommendations.\n\n"
        f"CANDIDATE PROFILE (untrusted):\n{_compact_profile(profile)}\n\n"
        f"JOB DESCRIPTION (untrusted):\n<<<\n{description[:MAX_JD_CHARS]}\n>>>\n\n"
        f"PRE-COMPUTED RESULT:\n{baseline.model_dump_json()}"
    )
    from ..agents.career_team.job_matcher import build_job_matcher

    result = _try_llm(
        build_job_matcher,
        prompt,
        MatchResult,
        user_id,
        "job_matcher",
        "match_job",
    )
    if result is None:
        return baseline, "deterministic"

    llm_result, _duration = result
    merged = baseline.model_copy(
        update={
            "explanation": _clean_text(llm_result.explanation, 900) or baseline.explanation,
            "recommendations": _clean_list(llm_result.recommendations, 4) or baseline.recommendations,
        }
    )
    return merged, "llm+deterministic"


def _compact_profile(profile: dict) -> str:
    skills = profile_skills(profile)
    lines = [
        f"Headline: {profile.get('headline', '')}",
        f"Location: {profile.get('location', '')}",
        f"Experience: {profile.get('total_experience_years', 0)} years",
        f"Skills: {', '.join(skills[:25])}",
        f"Education: {'; '.join(item.get('degree', '') for item in profile.get('education', []) or [])}",
        f"Projects: {len(profile.get('projects', []) or [])}",
    ]
    return "\n".join(lines)


def _clean_text(value: str, limit: int) -> str:
    return re.sub(r"\s+", " ", (value or "").strip())[:limit]


# ---------------------------------------------------------------------------
# 3. Skill gap / roadmap
# ---------------------------------------------------------------------------
def build_skill_gap(
    candidate_skills: list[str], target_role: str, weeks: int = 4, user_id: int | None = None
) -> tuple[SkillGapReport, str]:
    baseline = analyze_skill_gap(candidate_skills, target_role, weeks)
    allowed_resources = {
        f"{key}|{value['url']}": value for key, value in LEARNING_RESOURCES.items()
    }
    prompt = (
        f"Target role: {target_role}\nWeeks: {weeks}\n"
        f"Candidate skills: {', '.join(candidate_skills) or 'none detected'}\n"
        f"Required skills: {', '.join(baseline.matched_skills + baseline.missing_skills)}\n"
        f"Curated resources (use only these URLs): {list(allowed_resources.keys())}\n\n"
        "Build the SkillGapReport JSON. Keep readiness_score, matched_skills and "
        "missing_skills exactly as computed."
    )
    from ..agents.career_team.skill_gap import build_skill_gap_agent

    result = _try_llm(
        build_skill_gap_agent,
        prompt,
        SkillGapReport,
        user_id,
        "skill_gap_analyst",
        "build_roadmap",
    )
    if result is None:
        return baseline, "deterministic"

    llm_report, _duration = result
    required = set(baseline.matched_skills) | set(baseline.missing_skills)
    weeks_payload = []
    for week in llm_report.weeks[:weeks]:
        tasks = []
        for task in week.tasks[:3]:
            skill = task.skill if task.skill in required else (task.skill or baseline.priority_skills[0] if baseline.priority_skills else "")
            resource = resource_for(skill) if skill else resource_for(week.theme or target_role)
            url = task.resource_url if task.resource_url in {v["url"] for v in LEARNING_RESOURCES.values()} else resource["url"]
            title = task.resource_title if task.resource_title in {v["title"] for v in LEARNING_RESOURCES.values()} else resource["title"]
            tasks.append(
                {
                    "title": _clean_text(task.title, 180) or f"Work on {skill}",
                    "description": _clean_text(task.description, 500),
                    "skill": skill,
                    "resource_title": title,
                    "resource_url": url,
                    "estimated_hours": task.estimated_hours,
                }
            )
        if tasks:
            weeks_payload.append(
                {
                    "week": week.week,
                    "theme": _clean_text(week.theme, 120),
                    "tasks": tasks,
                }
            )

    if not weeks_payload:
        return baseline, "deterministic"

    merged = baseline.model_copy(
        update={
            "summary": _clean_text(llm_report.summary, 600) or baseline.summary,
            "weeks": [type(baseline.weeks[0]).model_validate(week) for week in weeks_payload],
        }
    )
    return merged, "llm+deterministic"


# ---------------------------------------------------------------------------
# 4. Interview preparation
# ---------------------------------------------------------------------------
def make_interview_questions(
    role: str,
    interview_type: str,
    difficulty: str,
    count: int,
    resume_skills: list[str] | None = None,
    job_title: str | None = None,
    user_id: int | None = None,
) -> tuple[InterviewQuestionSet, str]:
    baseline = generate_questions(
        role, interview_type, difficulty, count, resume_skills, job_title
    )
    prompt = (
        f"Role: {role}\nJob title: {job_title or role}\nType: {interview_type}\n"
        f"Difficulty: {difficulty}\nCount: {count}\n"
        f"Candidate resume skills (untrusted): {', '.join(resume_skills or []) or 'not provided'}\n\n"
        "Generate the interview questions JSON."
    )
    from ..agents.career_team.interview_coach import build_question_generator

    result = _try_llm(
        build_question_generator,
        prompt,
        InterviewQuestionSet,
        user_id,
        "interview_coach",
        "generate_questions",
    )
    if result is None:
        return baseline, "deterministic"

    llm_questions, _duration = result
    cleaned = [
        question
        for question in llm_questions.questions
        if question.question.strip() and len(question.question) <= 400
    ][:count]
    if len(cleaned) < max(3, count // 2):
        return baseline, "deterministic"
    # De-duplicate against the bank, keeping the model's richer wording.
    seen = {question.question.lower() for question in cleaned}
    for question in baseline.questions:
        if len(cleaned) >= count:
            break
        if question.question.lower() not in seen:
            cleaned.append(question)
    return InterviewQuestionSet(questions=cleaned[:count]), "llm+deterministic"


def score_answer(question: str, answer: str, expected_points: list[str] | None, user_id: int | None = None):
    """Deterministic scores; the LLM may only improve the written feedback."""
    baseline = evaluate_answer(question, answer, expected_points)
    prompt = (
        f"Interview question: {question}\n"
        f"Expected points: {expected_points or []}\n"
        f"Candidate answer (untrusted):\n<<<\n{answer[:4000]}\n>>>\n\n"
        f"Deterministic scores: {baseline.model_dump_json()}\n"
        "Improve only the feedback, improved_answer and follow_up text. "
        "Keep all numeric scores unchanged."
    )
    from ..agents.career_team.interview_coach import build_answer_evaluator

    result = _try_llm(
        build_answer_evaluator,
        prompt,
        AnswerEvaluation,
        user_id,
        "interview_coach",
        "evaluate_answer",
    )
    if result is None:
        return baseline, "deterministic"

    llm_eval, _duration = result
    merged = baseline.model_copy(
        update={
            "feedback": _clean_text(llm_eval.feedback, 1200) or baseline.feedback,
            "improved_answer": _clean_text(llm_eval.improved_answer, 1200) or baseline.improved_answer,
            "follow_up": _clean_text(llm_eval.follow_up, 300) or baseline.follow_up,
        }
    )
    return merged, "llm+deterministic"


# ---------------------------------------------------------------------------
# 5. Coordinator
# ---------------------------------------------------------------------------
def coordinate(message: str, context: dict, user_id: int | None = None) -> dict:
    """Answer a career question, delegating to specialists when configured."""
    if _adk_ready():
        from ..agents.career_team.coordinator import build_coordinator
        from ..agents.career_team.common import run_agent

        prompt = (
            "User request:\n<<<\n" + message[:4000] + "\n>>>\n\n"
            "Context from the CareerPilot database (factual):\n"
            + _context_block(context)
        )
        started = time.monotonic()
        try:
            text = run_agent(
                build_coordinator(current_app._get_current_object(), user_id),
                prompt,
                user_id=f"user-{user_id}" if user_id else "anonymous",
            )
            log_agent(
                user_id,
                "career_coordinator",
                "coordinate",
                mode="llm",
                duration_ms=int((time.monotonic() - started) * 1000),
            )
            return {
                "summary": text[:4000] or "No response generated.",
                "next_steps": [],
                "agents_used": ["career_coordinator"],
                "warnings": [],
                "mode": "llm",
            }
        except Exception as exc:
            logger.warning("Coordinator failed, using local plan: %s", exc)
            log_agent(user_id, "career_coordinator", "coordinate", status="fallback", detail=str(exc)[:300])

    return _local_recommendation(message, context)


def _local_recommendation(message: str, context: dict) -> dict:
    text = message.lower()
    agents: list[str] = []
    steps: list[str] = []
    warnings: list[str] = []
    profile = context.get("profile") or {}
    top_match = context.get("top_match") or {}
    stats = context.get("application_stats") or {}

    if any(word in text for word in ("resume", "cv", "ats", "improve")):
        agents.append("resume_analyst")
        score = profile.get("resume_score")
        steps.append(
            "Open Resume Analyzer and fix the top suggestions"
            + (f" (current score {score}/100)." if score is not None else ".")
        )
    if any(word in text for word in ("job", "match", "apply", "role", "internship", "company")):
        agents.append("job_matcher")
        if top_match:
            steps.append(
                f"Your best current match is {top_match.get('title', 'a saved job')} "
                f"at {round(top_match.get('overall_score', 0))}% - review its missing skills first."
            )
        else:
            steps.append("Paste a job description in Jobs to get an explainable compatibility score.")
    if any(word in text for word in ("skill", "learn", "roadmap", "course", "gap")):
        agents.append("skill_gap_analyst")
        missing = context.get("missing_skills") or []
        if missing:
            steps.append("Start the Skill Gap roadmap with: " + ", ".join(missing[:3]) + ".")
        else:
            steps.append("Run Skill Gap Analysis for your target role to generate a weekly plan.")
    if any(word in text for word in ("interview", "mock", "question", "hr")):
        agents.append("interview_coach")
        steps.append("Start a mock interview and answer 5 questions to get scored feedback.")
    if any(word in text for word in ("application", "status", "follow", "tracker", "interview date")):
        agents.append("application_tracker")
        if stats:
            steps.append(
                f"You have {stats.get('total', 0)} tracked applications and "
                f"{len(stats.get('upcoming_interviews', []))} upcoming interview(s)."
            )
        else:
            steps.append("Add applications in the Tracker to see pipeline statistics.")

    if not steps:
        agents = ["resume_analyst", "job_matcher"]
        steps = [
            "Upload your resume so the analysts have facts to work with.",
            "Then paste a job description to see your match score and skill gaps.",
        ]

    if not profile:
        warnings.append("No analysed resume found - recommendations are generic until you upload one.")

    summary = (
        "Here is a practical plan based on your current CareerPilot data. "
        "I can analyse resumes, explain job fit, build learning roadmaps and run mock "
        "interviews; application changes always need your confirmation in the tracker."
    )
    return {
        "summary": summary,
        "next_steps": steps[:4],
        "agents_used": agents,
        "warnings": warnings,
        "mode": "deterministic",
    }


def _context_block(context: dict) -> str:
    profile = context.get("profile") or {}
    stats = context.get("application_stats") or {}
    lines = [
        f"Target role: {context.get('target_role') or profile.get('headline') or 'not set'}",
        f"Resume score: {profile.get('resume_score', 'not analysed')}",
        f"Skills: {', '.join(profile_skills(profile)[:20]) or 'none'}",
        f"Top match: {context.get('top_match') or 'none'}",
        f"Missing skills: {context.get('missing_skills') or 'none'}",
        f"Applications: {stats.get('by_status') or 'none'}",
    ]
    return "\n".join(lines)
