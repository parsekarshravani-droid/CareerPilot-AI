"""Pydantic models.

Two jobs:
1. Validate API request bodies (``*Input`` models).
2. Validate and normalise **agent output** so an LLM can never inject an
   unexpected type, an out-of-range score or a fabricated extra field.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

APPLICATION_STATUS_LITERAL = Literal[
    "Saved", "Applied", "Assessment", "Interview", "Offer", "Rejected"
]


class StrictModel(BaseModel):
    """Reject unknown keys so agent output cannot smuggle fields."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


# ---------------------------------------------------------------------------
# Resume analysis (Resume Analyst Agent output)
# ---------------------------------------------------------------------------
class EducationItem(StrictModel):
    institution: str = ""
    degree: str = ""
    field_of_study: str = ""
    start_year: str = ""
    end_year: str = ""
    grade: str = ""


class ExperienceItem(StrictModel):
    company: str = ""
    title: str = ""
    start_date: str = ""
    end_date: str = ""
    description: str = ""
    technologies: list[str] = Field(default_factory=list)


class ProjectItem(StrictModel):
    name: str = ""
    description: str = ""
    technologies: list[str] = Field(default_factory=list)
    highlights: list[str] = Field(default_factory=list)


class CertificationItem(StrictModel):
    name: str = ""
    issuer: str = ""
    year: str = ""


class CandidateProfile(StrictModel):
    full_name: str = ""
    email: str = ""
    phone: str = ""
    location: str = ""
    headline: str = ""
    summary: str = ""
    total_experience_years: float = 0.0
    education: list[EducationItem] = Field(default_factory=list)
    technical_skills: list[str] = Field(default_factory=list)
    soft_skills: list[str] = Field(default_factory=list)
    projects: list[ProjectItem] = Field(default_factory=list)
    experience: list[ExperienceItem] = Field(default_factory=list)
    certifications: list[CertificationItem] = Field(default_factory=list)
    missing_sections: list[str] = Field(default_factory=list)
    strengths: list[str] = Field(default_factory=list)
    weaknesses: list[str] = Field(default_factory=list)
    improvement_suggestions: list[str] = Field(default_factory=list)
    resume_score: int = Field(default=0, ge=0, le=100)

    @field_validator("technical_skills", "soft_skills", mode="before")
    @classmethod
    def _dedupe_skills(cls, value: Any) -> list[str]:
        if value is None:
            return []
        seen: set[str] = set()
        cleaned: list[str] = []
        for item in value:
            text = str(item).strip()
            if text and text.lower() not in seen:
                seen.add(text.lower())
                cleaned.append(text)
        return cleaned

    @field_validator("total_experience_years", mode="before")
    @classmethod
    def _clamp_years(cls, value: Any) -> float:
        try:
            years = float(value)
        except (TypeError, ValueError):
            return 0.0
        return max(0.0, min(years, 50.0))


# ---------------------------------------------------------------------------
# Job matching (Job Matching Agent output)
# ---------------------------------------------------------------------------
class MatchResult(StrictModel):
    overall_score: float = Field(ge=0, le=100)
    skill_score: float = Field(ge=0, le=100)
    experience_score: float = Field(ge=0, le=100)
    role_score: float = Field(ge=0, le=100)
    location_score: float = Field(ge=0, le=100)
    matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    explanation: str = ""
    recommendations: list[str] = Field(default_factory=list)
    job_title: str = ""
    company: str = ""
    location: str = ""
    job_type: str = ""


# ---------------------------------------------------------------------------
# Skill gap (Skill Gap Analysis Agent output)
# ---------------------------------------------------------------------------
class RoadmapTaskPlan(StrictModel):
    title: str
    description: str = ""
    skill: str = ""
    resource_title: str = ""
    resource_url: str = ""
    estimated_hours: int = Field(default=3, ge=1, le=20)


class RoadmapWeek(StrictModel):
    week: int = Field(ge=1, le=26)
    theme: str = ""
    tasks: list[RoadmapTaskPlan] = Field(default_factory=list)


class SkillGapReport(StrictModel):
    target_role: str
    readiness_score: float = Field(default=0, ge=0, le=100)
    matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    priority_skills: list[str] = Field(default_factory=list)
    summary: str = ""
    weeks: list[RoadmapWeek] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Interview (Interview Preparation Agent output)
# ---------------------------------------------------------------------------
class InterviewQuestionPlan(StrictModel):
    question: str
    category: str = "general"
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    expected_points: list[str] = Field(default_factory=list)


class InterviewQuestionSet(StrictModel):
    questions: list[InterviewQuestionPlan] = Field(default_factory=list, max_length=20)


class AnswerEvaluation(StrictModel):
    score: float = Field(ge=0, le=100)
    correctness: float = Field(default=0, ge=0, le=100)
    clarity: float = Field(default=0, ge=0, le=100)
    relevance: float = Field(default=0, ge=0, le=100)
    depth: float = Field(default=0, ge=0, le=100)
    feedback: str = ""
    improved_answer: str = ""
    follow_up: str = ""


# ---------------------------------------------------------------------------
# Coordinator output
# ---------------------------------------------------------------------------
class CareerRecommendation(StrictModel):
    summary: str = ""
    next_steps: list[str] = Field(default_factory=list)
    agents_used: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Request bodies
# ---------------------------------------------------------------------------
EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$"
PASSWORD_MIN = 8


class RegisterInput(StrictModel):
    email: str = Field(pattern=EMAIL_PATTERN, max_length=255)
    password: str = Field(min_length=PASSWORD_MIN, max_length=128)
    full_name: str = Field(min_length=2, max_length=120)
    target_role: str | None = Field(default=None, max_length=120)

    @field_validator("email")
    @classmethod
    def _lower_email(cls, value: str) -> str:
        return value.lower()


class LoginInput(StrictModel):
    email: str = Field(pattern=EMAIL_PATTERN, max_length=255)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def _lower_email(cls, value: str) -> str:
        return value.lower()


class ProfileUpdateInput(StrictModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    headline: str | None = Field(default=None, max_length=160)
    location: str | None = Field(default=None, max_length=120)
    target_role: str | None = Field(default=None, max_length=120)
    phone: str | None = Field(default=None, max_length=40)


class MatchJobInput(StrictModel):
    job_id: int | None = None
    resume_id: int | None = None
    description: str | None = Field(default=None, max_length=20000)
    title: str | None = Field(default=None, max_length=200)
    company: str | None = Field(default=None, max_length=200)
    location: str | None = Field(default=None, max_length=160)
    job_type: str | None = Field(default=None, max_length=40)
    url: str | None = Field(default=None, max_length=600)

    @model_validator(mode="after")
    def _needs_source(self):
        if self.job_id is None and not (self.description and self.description.strip()):
            raise ValueError("Provide either job_id or a job description")
        return self


class SaveJobInput(StrictModel):
    title: str = Field(min_length=2, max_length=200)
    company: str = Field(default="", max_length=200)
    location: str = Field(default="", max_length=160)
    job_type: str = Field(default="", max_length=40)
    description: str = Field(min_length=20, max_length=20000)
    url: str = Field(default="", max_length=600)
    salary_range: str = Field(default="", max_length=120)
    source: str = Field(default="manual", max_length=40)


class ImportJobUrlInput(StrictModel):
    url: str = Field(min_length=8, max_length=600)


class SkillAnalyzeInput(StrictModel):
    target_role: str = Field(min_length=2, max_length=120)
    resume_id: int | None = None
    weeks: int = Field(default=4, ge=1, le=12)


class InterviewStartInput(StrictModel):
    role: str = Field(min_length=2, max_length=160)
    interview_type: Literal["technical", "hr", "mixed"] = "technical"
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    resume_id: int | None = None
    job_id: int | None = None
    question_count: int = Field(default=5, ge=1, le=12)


class InterviewAnswerInput(StrictModel):
    question_id: int
    answer: str = Field(min_length=1, max_length=8000)


class ApplicationInput(StrictModel):
    company: str = Field(min_length=1, max_length=200)
    role: str = Field(min_length=1, max_length=200)
    status: APPLICATION_STATUS_LITERAL = "Saved"
    location: str = Field(default="", max_length=160)
    salary: str = Field(default="", max_length=80)
    applied_date: date | None = None
    interview_date: datetime | None = None
    follow_up_date: date | None = None
    notes: str = Field(default="", max_length=4000)
    source: str = Field(default="", max_length=80)
    job_id: int | None = None


class ApplicationUpdateInput(StrictModel):
    company: str | None = Field(default=None, min_length=1, max_length=200)
    role: str | None = Field(default=None, min_length=1, max_length=200)
    status: APPLICATION_STATUS_LITERAL | None = None
    location: str | None = Field(default=None, max_length=160)
    salary: str | None = Field(default=None, max_length=80)
    applied_date: date | None = None
    interview_date: datetime | None = None
    follow_up_date: date | None = None
    notes: str | None = Field(default=None, max_length=4000)
    source: str | None = Field(default=None, max_length=80)


class ChatInput(StrictModel):
    message: str = Field(min_length=2, max_length=4000)
    resume_id: int | None = None
    job_id: int | None = None


def validation_errors(exc) -> list[dict]:
    """Flatten a pydantic ValidationError into JSON-safe details."""
    return [
        {"field": ".".join(str(part) for part in err["loc"]), "message": err["msg"]}
        for err in exc.errors()
    ]
