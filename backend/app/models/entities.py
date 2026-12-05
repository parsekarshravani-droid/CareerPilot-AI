"""SQLAlchemy models for CareerPilot AI.

Eleven normalized tables with primary keys, foreign keys, timestamps,
uniqueness constraints and cascading deletes so that removing a user removes
all of their private career data.
"""

from __future__ import annotations

import json
from datetime import date, datetime, timezone

from sqlalchemy import CheckConstraint, UniqueConstraint, func

from ..extensions import db

APPLICATION_STATUSES = ("Saved", "Applied", "Assessment", "Interview", "Offer", "Rejected")
RESUME_STATUSES = ("pending", "processing", "ready", "failed")
INTERVIEW_TYPES = ("technical", "hr", "mixed")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def iso(value: datetime | date | None) -> str | None:
    return value.isoformat() if value else None


class TimestampMixin:
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(
        db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )


# ---------------------------------------------------------------------------
# 1. users
# ---------------------------------------------------------------------------
class User(TimestampMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    full_name = db.Column(db.String(120), nullable=False)
    headline = db.Column(db.String(160))
    location = db.Column(db.String(120))
    target_role = db.Column(db.String(120))
    phone = db.Column(db.String(40))

    resumes = db.relationship(
        "Resume", back_populates="user", cascade="all, delete-orphan", lazy="dynamic"
    )
    skills = db.relationship(
        "Skill", back_populates="user", cascade="all, delete-orphan", lazy="dynamic"
    )
    jobs = db.relationship(
        "Job", back_populates="user", cascade="all, delete-orphan", lazy="dynamic"
    )
    applications = db.relationship(
        "Application",
        back_populates="user",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )
    roadmaps = db.relationship(
        "LearningRoadmap",
        back_populates="user",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )
    interview_sessions = db.relationship(
        "InterviewSession",
        back_populates="user",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )

    def to_dict(self, include_email: bool = True) -> dict:
        payload = {
            "id": self.id,
            "full_name": self.full_name,
            "headline": self.headline,
            "location": self.location,
            "target_role": self.target_role,
            "created_at": iso(self.created_at),
        }
        if include_email:
            payload["email"] = self.email
            payload["phone"] = self.phone
        return payload


# ---------------------------------------------------------------------------
# 2. resumes
# ---------------------------------------------------------------------------
class Resume(TimestampMixin, db.Model):
    __tablename__ = "resumes"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    original_filename = db.Column(db.String(255), nullable=False)
    stored_filename = db.Column(db.String(255), nullable=False)
    storage_path = db.Column(db.String(512), nullable=False)
    file_type = db.Column(db.String(10), nullable=False)
    file_size = db.Column(db.Integer, default=0)
    raw_text = db.Column(db.Text)
    analysis = db.Column(db.JSON)
    resume_score = db.Column(db.Integer)
    status = db.Column(db.String(20), nullable=False, default="pending")
    error_message = db.Column(db.String(500))
    is_primary = db.Column(db.Boolean, default=False, nullable=False)

    user = db.relationship("User", back_populates="resumes")
    matches = db.relationship(
        "JobMatch", back_populates="resume", cascade="all, delete-orphan", lazy="dynamic"
    )

    __table_args__ = (
        CheckConstraint("status IN ('pending','processing','ready','failed')", name="ck_resume_status"),
    )

    def to_dict(self, include_analysis: bool = True, include_text: bool = False) -> dict:
        payload = {
            "id": self.id,
            "original_filename": self.original_filename,
            "file_type": self.file_type,
            "file_size": self.file_size,
            "status": self.status,
            "resume_score": self.resume_score,
            "error_message": self.error_message,
            "is_primary": self.is_primary,
            "created_at": iso(self.created_at),
            "updated_at": iso(self.updated_at),
        }
        if include_analysis:
            payload["analysis"] = self.analysis
        if include_text:
            payload["raw_text"] = self.raw_text
        return payload


# ---------------------------------------------------------------------------
# 3. skills
# ---------------------------------------------------------------------------
class Skill(TimestampMixin, db.Model):
    __tablename__ = "skills"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name = db.Column(db.String(80), nullable=False)
    canonical_name = db.Column(db.String(80), nullable=False)
    category = db.Column(db.String(40))
    proficiency = db.Column(db.Integer, default=3)  # 1..5
    source = db.Column(db.String(40), default="resume")

    user = db.relationship("User", back_populates="skills")

    __table_args__ = (UniqueConstraint("user_id", "canonical_name", name="uq_user_skill"),)


# ---------------------------------------------------------------------------
# 4. jobs
# ---------------------------------------------------------------------------
class Job(TimestampMixin, db.Model):
    __tablename__ = "jobs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    company = db.Column(db.String(200))
    location = db.Column(db.String(160))
    job_type = db.Column(db.String(40))  # Internship / Full-time / ...
    description = db.Column(db.Text, nullable=False)
    url = db.Column(db.String(600))
    source = db.Column(db.String(40), default="manual")
    salary_range = db.Column(db.String(120))
    is_saved = db.Column(db.Boolean, default=True, nullable=False)

    user = db.relationship("User", back_populates="jobs")
    matches = db.relationship(
        "JobMatch", back_populates="job", cascade="all, delete-orphan", lazy="dynamic"
    )

    def to_dict(self, latest_match: dict | None = None) -> dict:
        payload = {
            "id": self.id,
            "title": self.title,
            "company": self.company,
            "location": self.location,
            "job_type": self.job_type,
            "url": self.url,
            "source": self.source,
            "salary_range": self.salary_range,
            "is_saved": self.is_saved,
            "description": self.description,
            "created_at": iso(self.created_at),
        }
        if latest_match is not None:
            payload["match"] = latest_match
        return payload


# ---------------------------------------------------------------------------
# 5. job_matches
# ---------------------------------------------------------------------------
class JobMatch(TimestampMixin, db.Model):
    __tablename__ = "job_matches"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    job_id = db.Column(db.Integer, db.ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    resume_id = db.Column(db.Integer, db.ForeignKey("resumes.id", ondelete="CASCADE"), nullable=False, index=True)
    overall_score = db.Column(db.Float, nullable=False, default=0.0)
    skill_score = db.Column(db.Float, default=0.0)
    experience_score = db.Column(db.Float, default=0.0)
    role_score = db.Column(db.Float, default=0.0)
    location_score = db.Column(db.Float, default=0.0)
    matched_skills = db.Column(db.JSON, default=list)
    missing_skills = db.Column(db.JSON, default=list)
    explanation = db.Column(db.Text)
    recommendations = db.Column(db.JSON, default=list)

    job = db.relationship("Job", back_populates="matches")
    resume = db.relationship("Resume", back_populates="matches")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "job_id": self.job_id,
            "resume_id": self.resume_id,
            "overall_score": round(self.overall_score or 0, 1),
            "breakdown": {
                "skills": round(self.skill_score or 0, 1),
                "experience": round(self.experience_score or 0, 1),
                "role": round(self.role_score or 0, 1),
                "location": round(self.location_score or 0, 1),
            },
            "matched_skills": self.matched_skills or [],
            "missing_skills": self.missing_skills or [],
            "explanation": self.explanation,
            "recommendations": self.recommendations or [],
            "created_at": iso(self.created_at),
        }


# ---------------------------------------------------------------------------
# 6. learning_roadmaps
# ---------------------------------------------------------------------------
class LearningRoadmap(TimestampMixin, db.Model):
    __tablename__ = "learning_roadmaps"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    resume_id = db.Column(db.Integer, db.ForeignKey("resumes.id", ondelete="SET NULL"))
    target_role = db.Column(db.String(120), nullable=False)
    total_weeks = db.Column(db.Integer, default=4, nullable=False)
    focus_skills = db.Column(db.JSON, default=list)
    summary = db.Column(db.Text)

    user = db.relationship("User", back_populates="roadmaps")
    tasks = db.relationship(
        "LearningTask",
        back_populates="roadmap",
        cascade="all, delete-orphan",
        order_by="LearningTask.week, LearningTask.order_index",
        lazy="selectin",
    )

    def progress(self) -> dict:
        total = len(self.tasks)
        done = sum(1 for task in self.tasks if task.completed)
        return {"completed": done, "total": total, "percent": round(done / total * 100) if total else 0}

    def to_dict(self) -> dict:
        weeks: dict[int, list] = {}
        for task in self.tasks:
            weeks.setdefault(task.week, []).append(task.to_dict())
        return {
            "id": self.id,
            "target_role": self.target_role,
            "total_weeks": self.total_weeks,
            "focus_skills": self.focus_skills or [],
            "summary": self.summary,
            "progress": self.progress(),
            "weeks": [{"week": week, "tasks": weeks[week]} for week in sorted(weeks)],
            "created_at": iso(self.created_at),
        }


# ---------------------------------------------------------------------------
# 7. learning_tasks
# ---------------------------------------------------------------------------
class LearningTask(TimestampMixin, db.Model):
    __tablename__ = "learning_tasks"

    id = db.Column(db.Integer, primary_key=True)
    roadmap_id = db.Column(
        db.Integer, db.ForeignKey("learning_roadmaps.id", ondelete="CASCADE"), nullable=False, index=True
    )
    week = db.Column(db.Integer, nullable=False, default=1)
    order_index = db.Column(db.Integer, nullable=False, default=0)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    skill = db.Column(db.String(80))
    resource_title = db.Column(db.String(200))
    resource_url = db.Column(db.String(600))
    estimated_hours = db.Column(db.Integer, default=3)
    completed = db.Column(db.Boolean, default=False, nullable=False)
    completed_at = db.Column(db.DateTime(timezone=True))

    roadmap = db.relationship("LearningRoadmap", back_populates="tasks")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "week": self.week,
            "title": self.title,
            "description": self.description,
            "skill": self.skill,
            "resource_title": self.resource_title,
            "resource_url": self.resource_url,
            "estimated_hours": self.estimated_hours,
            "completed": self.completed,
            "completed_at": iso(self.completed_at),
        }


# ---------------------------------------------------------------------------
# 8. interview_sessions
# ---------------------------------------------------------------------------
class InterviewSession(TimestampMixin, db.Model):
    __tablename__ = "interview_sessions"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    resume_id = db.Column(db.Integer, db.ForeignKey("resumes.id", ondelete="SET NULL"))
    job_id = db.Column(db.Integer, db.ForeignKey("jobs.id", ondelete="SET NULL"))
    role = db.Column(db.String(160), nullable=False)
    interview_type = db.Column(db.String(20), nullable=False, default="technical")
    difficulty = db.Column(db.String(20), nullable=False, default="medium")
    status = db.Column(db.String(20), nullable=False, default="active")
    overall_score = db.Column(db.Float)
    summary = db.Column(db.Text)
    strengths = db.Column(db.JSON, default=list)
    improvements = db.Column(db.JSON, default=list)
    answered_count = db.Column(db.Integer, default=0, nullable=False)

    user = db.relationship("User", back_populates="interview_sessions")
    questions = db.relationship(
        "InterviewQuestion",
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="InterviewQuestion.order_index",
        lazy="selectin",
    )

    __table_args__ = (
        CheckConstraint("interview_type IN ('technical','hr','mixed')", name="ck_interview_type"),
    )

    def to_dict(self, include_questions: bool = True) -> dict:
        payload = {
            "id": self.id,
            "role": self.role,
            "interview_type": self.interview_type,
            "difficulty": self.difficulty,
            "status": self.status,
            "overall_score": round(self.overall_score, 1) if self.overall_score is not None else None,
            "summary": self.summary,
            "strengths": self.strengths or [],
            "improvements": self.improvements or [],
            "answered_count": self.answered_count,
            "question_count": len(self.questions),
            "created_at": iso(self.created_at),
        }
        if include_questions:
            payload["questions"] = [question.to_dict() for question in self.questions]
        return payload


# ---------------------------------------------------------------------------
# 9. interview_questions
# ---------------------------------------------------------------------------
class InterviewQuestion(TimestampMixin, db.Model):
    __tablename__ = "interview_questions"

    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(
        db.Integer, db.ForeignKey("interview_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    order_index = db.Column(db.Integer, nullable=False, default=0)
    question = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(60), default="general")
    difficulty = db.Column(db.String(20), default="medium")
    expected_points = db.Column(db.JSON, default=list)
    answer = db.Column(db.Text)
    score = db.Column(db.Float)
    feedback = db.Column(db.JSON)
    answered_at = db.Column(db.DateTime(timezone=True))

    session = db.relationship("InterviewSession", back_populates="questions")

    def to_dict(self, include_expected: bool = False) -> dict:
        """Expected points stay server-side so the mock interview is not spoilt."""
        payload = {
            "id": self.id,
            "order_index": self.order_index,
            "question": self.question,
            "category": self.category,
            "difficulty": self.difficulty,
            "answer": self.answer,
            "score": round(self.score, 1) if self.score is not None else None,
            "feedback": self.feedback,
            "answered_at": iso(self.answered_at),
        }
        if include_expected:
            payload["expected_points"] = self.expected_points or []
        return payload


# ---------------------------------------------------------------------------
# 10. applications
# ---------------------------------------------------------------------------
class Application(TimestampMixin, db.Model):
    __tablename__ = "applications"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    job_id = db.Column(db.Integer, db.ForeignKey("jobs.id", ondelete="SET NULL"))
    company = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(200), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="Saved")
    location = db.Column(db.String(160))
    salary = db.Column(db.String(80))
    applied_date = db.Column(db.Date)
    interview_date = db.Column(db.DateTime(timezone=True))
    follow_up_date = db.Column(db.Date)
    notes = db.Column(db.Text)
    source = db.Column(db.String(80))

    user = db.relationship("User", back_populates="applications")
    job = db.relationship("Job")

    __table_args__ = (
        CheckConstraint(
            "status IN ('Saved','Applied','Assessment','Interview','Offer','Rejected')",
            name="ck_application_status",
        ),
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "job_id": self.job_id,
            "company": self.company,
            "role": self.role,
            "status": self.status,
            "location": self.location,
            "salary": self.salary,
            "applied_date": iso(self.applied_date),
            "interview_date": iso(self.interview_date),
            "follow_up_date": iso(self.follow_up_date),
            "notes": self.notes,
            "source": self.source,
            "created_at": iso(self.created_at),
            "updated_at": iso(self.updated_at),
        }


# ---------------------------------------------------------------------------
# 11. agent_logs
# ---------------------------------------------------------------------------
class AgentLog(TimestampMixin, db.Model):
    __tablename__ = "agent_logs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), index=True)
    agent_name = db.Column(db.String(80), nullable=False)
    action = db.Column(db.String(120), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="success")
    mode = db.Column(db.String(20), default="deterministic")  # or "llm"
    detail = db.Column(db.Text)
    duration_ms = db.Column(db.Integer, default=0)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "agent_name": self.agent_name,
            "action": self.action,
            "status": self.status,
            "mode": self.mode,
            "detail": self.detail,
            "duration_ms": self.duration_ms,
            "created_at": iso(self.created_at),
        }


def count_rows(model) -> int:
    return db.session.query(func.count(model.id)).scalar() or 0


def safe_json(value) -> str:
    return json.dumps(value, default=str)
