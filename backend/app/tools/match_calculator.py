"""Explainable, deterministic job compatibility scoring.

The LLM never produces the percentage. Scores come from this module so the
same resume and job description always produce the same result, and each
component can be explained to the user.
"""

from __future__ import annotations

import re
from typing import Any

from ..schemas.pydantic_models import MatchResult
from .resume_heuristics import profile_skills, profile_to_dict
from .skill_data import (
    ROLE_SKILLS,
    canonical_skill,
    extract_skills,
    infer_role,
    required_skills_for_role,
)

YEARS_RE = re.compile(r"(\d{1,2})\s*\+?\s*(?:years?|yrs?)", re.IGNORECASE)
JOB_TYPE_KEYWORDS = {
    "internship": "Internship",
    "intern": "Internship",
    "full-time": "Full-time",
    "full time": "Full-time",
    "part-time": "Part-time",
    "contract": "Contract",
    "freelance": "Freelance",
}


def parse_experience_requirement(description: str) -> int:
    match = YEARS_RE.search(description or "")
    if not match:
        return 0
    return min(int(match.group(1)), 20)


def detect_job_type(description: str) -> str:
    lowered = (description or "").lower()
    for keyword, label in JOB_TYPE_KEYWORDS.items():
        if keyword in lowered:
            return label
    return "Full-time"


def extract_job_requirements(description: str) -> list[str]:
    required = extract_skills(description)
    if not required:
        required = required_skills_for_role(infer_role(description))
    # Keep soft skills out of the technical coverage denominator.
    return [skill for skill in required if skill not in ("Communication", "Teamwork", "Leadership")]


def parse_job_description(text: str) -> dict[str, str]:
    """Best-effort label parsing for pasted job descriptions."""
    text = (text or "").strip()
    lines = [line.strip() for line in text.split("\n") if line.strip()]
    data = {"title": "", "company": "", "location": "", "job_type": ""}

    labelled = {
        "title": r"(?:job title|role|position)\s*[:\-]\s*(.+)",
        "company": r"(?:company|organisation|organization|employer)\s*[:\-]\s*(.+)",
        "location": r"(?:location|city)\s*[:\-]\s*(.+)",
        "job_type": r"(?:job type|employment type|type)\s*[:\-]\s*(.+)",
    }
    for key, pattern in labelled.items():
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            data[key] = match.group(1).strip()[:160]

    if not data["title"] and lines:
        first = lines[0]
        if len(first) <= 120 and ":" not in first:
            data["title"] = first
        else:
            role = infer_role(text)
            data["title"] = role.title()
    if not data["job_type"]:
        data["job_type"] = detect_job_type(text)
    return data


def _location_score(candidate_location: str, job_location: str, description: str) -> tuple[float, str]:
    candidate = (candidate_location or "").lower().strip()
    job = (job_location or "").lower().strip()
    haystack = f"{job} {description or ''}".lower()
    if "remote" in haystack:
        return 100.0, "Role is remote-friendly"
    if not candidate:
        return 65.0, "Candidate location not stated"
    if not job and job_location == "":
        return 70.0, "Job location not stated"
    candidate_city = candidate.split(",")[0].strip()
    if candidate_city and candidate_city in haystack:
        return 100.0, f"Location match: {candidate_city.title()}"
    if "india" in candidate and "india" in haystack:
        return 75.0, "Same country, different city"
    return 40.0, "Different location"


def _role_score(profile: dict[str, Any], job_title: str, description: str) -> tuple[float, str]:
    target = job_title or infer_role(description)
    role_skills = set(ROLE_SKILLS.get(infer_role(target), []))
    if not role_skills:
        return 60.0, "No standard role profile to compare"

    candidate = set(profile_skills(profile))
    overlap = role_skills & candidate
    ratio = len(overlap) / len(role_skills)

    headline = (
        f"{profile.get('headline', '')} {' '.join(item.get('title', '') for item in profile.get('experience', []) or [])}"
    ).lower()
    title_tokens = [token for token in re.split(r"[^a-z]+", target.lower()) if len(token) > 3]
    title_hits = sum(1 for token in title_tokens if token in headline)
    title_bonus = 20.0 if title_tokens and title_hits == len(title_tokens) else (10.0 if title_hits else 0.0)

    score = min(100.0, ratio * 80 + title_bonus)
    reason = f"{len(overlap)}/{len(role_skills)} core role skills recognised"
    return score, reason


def _experience_score(profile: dict[str, Any], required_years: int) -> tuple[float, str]:
    candidate_years = float(profile.get("total_experience_years") or 0)
    internships = len(profile.get("experience") or [])
    projects = len(profile.get("projects") or [])

    if required_years <= 0:
        score = 70.0 + min(projects * 4, 16) + min(internships * 4, 12)
        return min(score, 100.0), "No explicit experience requirement"

    if candidate_years >= required_years:
        return 100.0, f"{candidate_years:g} yrs meets the {required_years}-yr requirement"

    ratio = candidate_years / required_years if required_years else 1
    project_credit = min(projects * 0.25, 1.0)
    score = min(100.0, (ratio + project_credit * 0.3) * 100)
    return score, f"{candidate_years:g} yrs vs {required_years} yrs required (projects partly compensate)"


def calculate_match(
    profile: dict[str, Any],
    job_description: str,
    job_title: str = "",
    company: str = "",
    location: str = "",
    job_type: str = "",
    job_location: str | None = None,
) -> MatchResult:
    """Compute a fully explainable match between a profile and a job."""
    data = profile_to_dict(profile)
    description = job_description or ""
    title = job_title or parse_job_description(description)["title"]
    company = company or parse_job_description(description)["company"]
    location = location or parse_job_description(description)["location"]
    job_type = job_type or detect_job_type(description)

    candidate_skills = {canonical_skill(skill) for skill in profile_skills(data)}
    required = extract_job_requirements(description)
    matched, missing = [], []
    for skill in required:
        canonical = canonical_skill(skill)
        (matched if canonical.lower() in {s.lower() for s in candidate_skills} else missing).append(canonical)

    if required:
        skill_score = len(matched) / len(required) * 100
        skill_reason = f"{len(matched)} of {len(required)} required skills matched"
    else:
        skill_score = 50.0
        skill_reason = "No specific skills could be extracted from the description"

    experience_score, experience_reason = _experience_score(
        data, parse_experience_requirement(description)
    )
    role_score, role_reason = _role_score(data, title, description)
    location_value = job_location if job_location is not None else location
    location_score, location_reason = _location_score(
        data.get("location", ""), location_value, description
    )

    overall = (
        skill_score * 0.55
        + experience_score * 0.15
        + role_score * 0.20
        + location_score * 0.10
    )
    overall = round(max(0.0, min(overall, 100.0)), 1)

    recommendations = []
    for skill in missing[:4]:
        recommendations.append(f"Add or strengthen {skill} evidence before applying.")
    if not data.get("projects"):
        recommendations.append("Add at least one project that proves the required stack.")
    if experience_score < 60:
        recommendations.append("Highlight internships, freelance or open-source work to cover experience.")
    if not recommendations:
        recommendations.append("Strong alignment - tailor your summary to this job and apply.")

    explanation = (
        f"{skill_reason}. {experience_reason}. {role_reason}. {location_reason}. "
        f"Overall weighted score: {overall:.1f}/100 "
        f"(skills 55%, experience 15%, role fit 20%, location 10%)."
    )

    return MatchResult(
        overall_score=overall,
        skill_score=round(skill_score, 1),
        experience_score=round(experience_score, 1),
        role_score=round(role_score, 1),
        location_score=round(location_score, 1),
        matched_skills=matched,
        missing_skills=missing,
        explanation=explanation,
        recommendations=recommendations[:5],
        job_title=title,
        company=company,
        location=location,
        job_type=job_type,
    )
