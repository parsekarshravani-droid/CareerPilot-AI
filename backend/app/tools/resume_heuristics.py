"""Deterministic resume analysis.

This module is the source of truth for resume facts. The Resume Analyst Agent
may *polish* the wording, but these functions decide what exists in the
document - so the system never invents qualifications.
"""

from __future__ import annotations

import re
from typing import Any

from ..schemas.pydantic_models import (
    CandidateProfile,
    CertificationItem,
    EducationItem,
    ExperienceItem,
    ProjectItem,
)
from .resume_parser import split_sections
from .skill_data import SOFT_SKILLS, canonical_skill, extract_skills

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?:(?:\+?\d{1,3}[\s-]?)?(?:\d[\s-]?){9,12}\d)")
YEAR_RE = re.compile(r"(19|20)\d{2}")
DATE_RANGE_RE = re.compile(
    r"((?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s*\d{4}|\d{4})"
    r"\s*(?:-|–|to)\s*"
    r"((?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s*\d{4}|\d{4}|present|current)",
    re.IGNORECASE,
)
DEGREE_KEYWORDS = (
    "b.tech", "btech", "b.e", "be ", "bachelor", "b.sc", "bsc", "bca", "mca",
    "m.tech", "mtech", "master", "mba", "m.sc", "msc", "phd", "diploma",
    "12th", "10th", "higher secondary", "hsc", "ssc",
)
INSTITUTION_KEYWORDS = ("university", "college", "institute", "school", "academy", "iit", "nit")
QUANTIFIED_RE = re.compile(r"\b\d+(?:\.\d+)?\s*(?:%|percent|users|students|projects|hours|x|k|million|lakh|crore)\b", re.IGNORECASE)
ACTION_VERBS = (
    "built", "developed", "designed", "implemented", "led", "created", "improved",
    "optimized", "deployed", "automated", "integrated", "reduced", "increased",
    "engineered", "launched", "migrated", "trained", "analyzed", "collaborated",
)


def _lines(value: str) -> list[str]:
    return [line.strip(" \t-•*|") for line in value.split("\n") if line.strip(" \t-•*|")]


def _extract_name(text: str) -> str:
    for line in _lines(text)[:6]:
        cleaned = line.strip()
        if (
            2 <= len(cleaned) <= 60
            and not EMAIL_RE.search(cleaned)
            and not re.search(r"\d", cleaned)
            and not cleaned.lower().startswith(("resume", "curriculum", "cv"))
            and len(cleaned.split()) <= 5
        ):
            return cleaned
    return ""


def _extract_location(text: str) -> str:
    match = re.search(r"(?:location|address|based in)\s*[:\-]\s*([^\n|]{3,80})", text, re.IGNORECASE)
    if match:
        return match.group(1).strip(" ,.")
    match = re.search(r"\b([A-Z][a-zA-Z ]{2,25}),\s*(India|USA|UK|Canada|Germany|Singapore|UAE|Australia)\b", text)
    return match.group(0).strip() if match else ""


def _extract_summary(sections: dict[str, str], text: str) -> str:
    candidate = sections.get("summary", "").strip()
    if candidate:
        return re.sub(r"\s+", " ", candidate)[:600]
    for block in re.split(r"\n\s*\n", text):
        cleaned = re.sub(r"\s+", " ", block).strip()
        if 60 <= len(cleaned) <= 600 and not EMAIL_RE.search(cleaned):
            return cleaned[:600]
    return ""


def _extract_education(sections: dict[str, str]) -> list[EducationItem]:
    block = sections.get("education", "")
    if not block:
        return []
    items: list[EducationItem] = []
    current: dict[str, str] | None = None
    for line in _lines(block):
        lowered = line.lower()
        if any(keyword in lowered for keyword in DEGREE_KEYWORDS):
            if current:
                items.append(EducationItem(**current))
            year_values = re.findall(r"(?:19|20)\d{2}", line)
            current = {
                "degree": line[:160],
                "institution": "",
                "start_year": year_values[0] if len(year_values) >= 2 else "",
                "end_year": year_values[-1] if year_values else "",
                "grade": _grade_of(line),
            }
        elif current and not current["end_year"] and re.fullmatch(
            r"[\s(]*(?:(?:19|20)\d{2}\s*[-\u2013\u2014to ]+\s*)?(?:(?:19|20)\d{2}|present|current|expected)[\s)]*",
            lowered,
        ):
            year_values = re.findall(r"(?:19|20)\d{2}", line)
            if year_values:
                current["end_year"] = year_values[-1]
                if len(year_values) >= 2:
                    current["start_year"] = year_values[0]
        elif current and any(keyword in lowered for keyword in INSTITUTION_KEYWORDS):
            current["institution"] = line[:160]
            if not current["end_year"]:
                year_values = re.findall(r"(?:19|20)\d{2}", line)
                if year_values:
                    current["end_year"] = year_values[-1]
            if not current["grade"]:
                current["grade"] = _grade_of(line)
    if current:
        items.append(EducationItem(**current))
    return items[:6]


def _grade_of(line: str) -> str:
    match = re.search(r"(\d{1,2}(?:\.\d{1,2})?\s*(?:cgpa|gpa|%|percent))", line, re.IGNORECASE)
    if match:
        return match.group(1)
    match = re.search(r"(?:cgpa|gpa)\s*[:\-]?\s*(\d{1,2}(?:\.\d{1,2})?)", line, re.IGNORECASE)
    return match.group(1) if match else ""


def _date_range(line: str) -> tuple[str, str]:
    match = DATE_RANGE_RE.search(line)
    if not match:
        return "", ""
    return match.group(1).strip(), match.group(2).strip()


def _extract_experience(sections: dict[str, str]) -> list[ExperienceItem]:
    block = sections.get("experience", "")
    if not block:
        return []
    lines = _lines(block)
    items: list[ExperienceItem] = []
    current: ExperienceItem | None = None
    for line in lines:
        lowered = line.lower()
        looks_like_header = (
            DATE_RANGE_RE.search(line) is not None
            or any(word in lowered for word in ("intern", "engineer", "developer", "analyst", "consultant", "trainee"))
        ) and len(line) <= 140
        if looks_like_header and " at " in lowered:
            if current:
                items.append(current)
            role, company = re.split(r"\s+at\s+", line, maxsplit=1, flags=re.IGNORECASE)
            start, end = _date_range(line)
            current = ExperienceItem(
                title=role.strip()[:120],
                company=company.strip()[:120],
                start_date=start,
                end_date=end,
            )
        elif current is not None:
            start, end = _date_range(line)
            if start and not current.start_date:
                current.start_date, current.end_date = start, end
                current.title = current.title or line[:120]
                continue
            if not current.company and any(k in lowered for k in ("pvt", "ltd", "inc", "technologies", "solutions", "labs")):
                current.company = line[:120]
                continue
            current.description = (current.description + " " + line).strip()[:800]
        elif DATE_RANGE_RE.search(line):
            start, end = _date_range(line)
            current = ExperienceItem(title=line[:120], start_date=start, end_date=end)
    if current:
        items.append(current)

    # Technology list per role, when mentioned later in the description.
    for item in items:
        item.technologies = extract_skills(f"{item.title} {item.description}")[:8]
    return items[:6]


def _extract_projects(sections: dict[str, str]) -> list[ProjectItem]:
    block = sections.get("projects", "")
    if not block:
        return []
    items: list[ProjectItem] = []
    current: ProjectItem | None = None
    for line in _lines(block):
        head, separator, tail = line.partition(":")
        starts_with_verb = line.lower().startswith(
            ("built", "developed", "created", "used", "implemented")
        )
        # "Project name: what it does" is the most common resume pattern.
        is_title = bool(
            separator
            and head.strip()
            and len(head) <= 70
            and not starts_with_verb
        ) or (
            current is None
            and len(line) <= 90
            and not line.endswith(".")
            and line[:1].isupper()
        )
        if is_title:
            if current:
                items.append(current)
            name = (head if separator else line).strip()
            description = (tail if separator else "").strip(" :-")
            current = ProjectItem(name=name[:120], description=description[:400])
        elif current is not None:
            current.description = (current.description + " " + line).strip()[:600]
    if current:
        items.append(current)
    for item in items:
        item.technologies = extract_skills(f"{item.name} {item.description}")[:8]
        item.highlights = [
            sentence.strip()
            for sentence in re.split(r"(?<=[.!?])\s+", item.description)
            if sentence.strip()
        ][:3]
    return items[:8]


def _extract_certifications(sections: dict[str, str]) -> list[CertificationItem]:
    block = sections.get("certifications", "")
    if not block:
        return []
    items: list[CertificationItem] = []
    for line in _lines(block)[:8]:
        year_match = re.search(r"(?:19|20)\d{2}", line)
        issuer = ""
        for separator in (" by ", " from ", " - ", " | ", ", "):
            if separator in line:
                parts = line.split(separator, 1)
                line, issuer = parts[0].strip(), parts[1].strip()
                break
        items.append(
            CertificationItem(
                name=line[:140],
                issuer=issuer[:100],
                year=year_match.group(0) if year_match else "",
            )
        )
    return [item for item in items if item.name]


def analyze_resume_text(text: str) -> CandidateProfile:
    """Extract a factual profile from resume text. Nothing is invented."""
    sections = split_sections(text)
    skills = extract_skills(text)
    technical = [skill for skill in skills if skill not in SOFT_SKILLS]
    soft = [skill for skill in skills if skill in SOFT_SKILLS]
    if not soft:
        soft = [skill for skill in ("Communication", "Teamwork", "Problem Solving") if skill.lower() in text.lower()]
    education = _extract_education(sections)
    experience = _extract_experience(sections)
    projects = _extract_projects(sections)
    certifications = _extract_certifications(sections)
    summary = _extract_summary(sections, text)
    missing = _missing_sections(sections, text)

    years = _estimate_experience_years(sections, experience)
    profile = CandidateProfile(
        full_name=_extract_name(text),
        email=(EMAIL_RE.search(text).group(0) if EMAIL_RE.search(text) else ""),
        phone=(PHONE_RE.search(text).group(0).strip() if PHONE_RE.search(text) else ""),
        location=_extract_location(text),
        headline=_headline(sections, experience, education, technical),
        summary=summary,
        total_experience_years=years,
        education=education,
        technical_skills=technical,
        soft_skills=soft,
        projects=projects,
        experience=experience,
        certifications=certifications,
        missing_sections=missing,
        strengths=_strengths(technical, projects, experience, certifications, text),
        weaknesses=[f"Missing section: {section}" for section in missing][:5],
        improvement_suggestions=_suggestions(missing, projects, experience, text, certifications),
    )
    profile.resume_score = calculate_resume_score(profile, text)
    return profile


def _headline(sections, experience, education, technical) -> str:
    if experience and experience[0].title:
        return experience[0].title[:120]
    if education and education[0].degree:
        degree = education[0].degree
        focus = ", ".join(technical[:3])
        return f"{degree} | {focus}"[:120] if focus else degree[:120]
    return ", ".join(technical[:3])[:120]


def _estimate_experience_years(sections, experience) -> float:
    block = sections.get("experience", "")
    years = [int(value) for value in re.findall(r"(?:19|20)\d{2}", block)]
    if len(years) >= 2:
        return float(max(0, min(max(years) - min(years), 15)))
    if experience:
        return 0.5
    return 0.0


def _missing_sections(sections: dict[str, str], text: str) -> list[str]:
    missing = []
    checks = {
        "Summary": sections.get("summary", ""),
        "Education": sections.get("education", ""),
        "Experience/Internships": sections.get("experience", ""),
        "Projects": sections.get("projects", ""),
        "Skills": sections.get("skills", ""),
        "Certifications": sections.get("certifications", ""),
    }
    for name, content in checks.items():
        if len(content.strip()) < 10:
            missing.append(name)
    if not EMAIL_RE.search(text):
        missing.append("Email contact")
    if not PHONE_RE.search(text):
        missing.append("Phone contact")
    return missing


def _strengths(technical, projects, experience, certifications, text) -> list[str]:
    strengths: list[str] = []
    if len(technical) >= 8:
        strengths.append(f"Broad technical toolkit ({len(technical)} recognised skills)")
    elif technical:
        strengths.append(f"Clear core stack: {', '.join(technical[:4])}")
    if projects:
        strengths.append(f"{len(projects)} project(s) demonstrate hands-on work")
    if experience:
        strengths.append("Internship/work experience is documented")
    if certifications:
        strengths.append(f"{len(certifications)} certification(s) show continuous learning")
    if QUANTIFIED_RE.search(text):
        strengths.append("Includes quantified impact metrics")
    if any(verb in text.lower() for verb in ACTION_VERBS):
        strengths.append("Uses action-oriented language")
    if not strengths:
        strengths.append("Resume text is readable and machine-parsable")
    return strengths[:6]


def _suggestions(missing, projects, experience, text, certifications) -> list[str]:
    suggestions: list[str] = []
    if "Summary" in missing:
        suggestions.append("Add a 3-line professional summary naming your target role and strongest skills.")
    if "Experience/Internships" in missing:
        suggestions.append("Add internships, freelance work or open-source contributions with dates and outcomes.")
    if not projects:
        suggestions.append("Add 2-3 projects with the problem, your approach, the stack and a measurable result.")
    if "Certifications" in missing:
        suggestions.append("List relevant certifications or completed courses (with issuer and year).")
    if not QUANTIFIED_RE.search(text):
        suggestions.append("Quantify impact, e.g. 'reduced API latency by 35%' instead of 'improved performance'.")
    if not certifications:
        suggestions.append("Add at least one recognised certification for your target role.")
    suggestions.append("Tailor the skills section to each job description before applying.")
    suggestions.append("Keep the resume to one page per year of experience and use ATS-friendly headings.")
    return suggestions[:8]


def calculate_resume_score(profile: CandidateProfile, text: str) -> int:
    """Deterministic 0-100 resume completeness/quality score."""
    score = 0
    if profile.email:
        score += 5
    if profile.phone:
        score += 3
    if profile.location:
        score += 2
    if len(profile.summary) >= 60:
        score += 8
    else:
        score += 2 if profile.summary else 0

    technical = len(profile.technical_skills)
    score += min(20, technical * 2)

    if profile.education:
        score += 14 if profile.education[0].institution else 10
    else:
        score += 0

    project_points = min(20, len(profile.projects) * 7)
    if any(QUANTIFIED_RE.search(project.description) for project in profile.projects):
        project_points = min(20, project_points + 3)
    score += project_points

    if profile.experience:
        score += 12 if any(item.company for item in profile.experience) else 8
    if profile.certifications:
        score += 5
    if QUANTIFIED_RE.search(text):
        score += 4
    if len(text) > 1200:
        score += 3
    if any(verb in text.lower() for verb in ACTION_VERBS):
        score += 2

    return int(max(0, min(score, 100)))


def profile_to_dict(profile: CandidateProfile | dict[str, Any]) -> dict[str, Any]:
    if isinstance(profile, CandidateProfile):
        return profile.model_dump()
    return dict(profile or {})


def profile_skills(profile: dict[str, Any] | CandidateProfile) -> list[str]:
    data = profile_to_dict(profile)
    combined = list(data.get("technical_skills") or []) + list(data.get("soft_skills") or [])
    return [canonical_skill(skill) for skill in combined]
