"""Mock interview sessions: generation, evaluation and history."""

from __future__ import annotations

from datetime import datetime, timezone

from ..extensions import db
from ..models import InterviewQuestion, InterviewSession, Job, Resume, User
from ..utils.errors import ApiError
from . import agent_service


def start(user: User, payload) -> tuple[InterviewSession, str]:
    resume = None
    if payload.resume_id:
        resume = Resume.query.filter_by(id=payload.resume_id, user_id=user.id).first()
        if resume is None:
            raise ApiError("Resume not found", 404)

    job = None
    if payload.job_id:
        job = Job.query.filter_by(id=payload.job_id, user_id=user.id).first()
        if job is None:
            raise ApiError("Job not found", 404)

    resume_skills = []
    if resume and resume.analysis:
        resume_skills = (resume.analysis.get("technical_skills") or [])[:6]

    questions, mode = agent_service.make_interview_questions(
        role=payload.role,
        interview_type=payload.interview_type,
        difficulty=payload.difficulty,
        count=payload.question_count,
        resume_skills=resume_skills,
        job_title=job.title if job else None,
        user_id=user.id,
    )
    if not questions.questions:
        raise ApiError("Could not generate interview questions", 502)

    session = InterviewSession(
        user_id=user.id,
        resume_id=resume.id if resume else None,
        job_id=job.id if job else None,
        role=payload.role,
        interview_type=payload.interview_type,
        difficulty=payload.difficulty,
        status="active",
    )
    db.session.add(session)
    db.session.flush()

    for index, question in enumerate(questions.questions):
        db.session.add(
            InterviewQuestion(
                session_id=session.id,
                order_index=index,
                question=question.question[:1000],
                category=question.category[:60],
                difficulty=question.difficulty,
                expected_points=question.expected_points,
            )
        )
    db.session.commit()
    return session, mode


def get_session(user_id: int, session_id: int) -> InterviewSession:
    session = InterviewSession.query.filter_by(id=session_id, user_id=user_id).first()
    if session is None:
        raise ApiError("Interview session not found", 404)
    return session


def answer(user_id: int, question_id: int, answer_text: str) -> tuple[InterviewQuestion, InterviewSession]:
    question = InterviewQuestion.query.get(question_id)
    if question is None or question.session.user_id != user_id:
        raise ApiError("Question not found", 404)
    session = question.session
    if session.status == "completed":
        raise ApiError("This interview is already completed", 409)

    evaluation, mode = agent_service.score_answer(
        question.question, answer_text, question.expected_points or [], user_id=user_id
    )
    question.answer = answer_text.strip()[:8000]
    question.score = evaluation.score
    question.feedback = {
        **evaluation.model_dump(),
        "analysis_mode": mode,
    }
    question.answered_at = datetime.now(timezone.utc)
    db.session.flush()

    _refresh_session(session)
    db.session.commit()
    return question, session


def _refresh_session(session: InterviewSession) -> None:
    answered = [question for question in session.questions if question.score is not None]
    session.answered_count = len(answered)
    if answered:
        session.overall_score = round(sum(question.score for question in answered) / len(answered), 1)

    criteria = {"correctness": [], "clarity": [], "relevance": [], "depth": []}
    for question in answered:
        feedback = question.feedback or {}
        for key in criteria:
            value = feedback.get(key)
            if isinstance(value, (int, float)):
                criteria[key].append(float(value))

    averages = {key: (sum(values) / len(values)) for key, values in criteria.items() if values}
    if averages:
        ordered = sorted(averages.items(), key=lambda item: item[1], reverse=True)
        strongest = ordered[0]
        weakest = ordered[-1]
        session.strengths = [f"{_label(strongest[0])} is your strongest dimension ({strongest[1]:.0f}/100)."]
        session.improvements = [
            f"Focus on {_label(weakest[0]).lower()} ({weakest[1]:.0f}/100) - "
            f"{_tip(weakest[0])}"
        ]

    total = len(session.questions)
    if total and session.answered_count >= total:
        session.status = "completed"
        session.summary = (
            f"Completed {session.answered_count} question(s) with an average score of "
            f"{session.overall_score or 0:.0f}/100 for the {session.role} "
            f"({session.interview_type}) round."
        )


def _label(key: str) -> str:
    return {
        "correctness": "Technical correctness",
        "clarity": "Clarity",
        "relevance": "Relevance",
        "depth": "Technical depth",
    }.get(key, key.title())


def _tip(key: str) -> str:
    return {
        "correctness": "revise the core concepts in your roadmap and name them explicitly.",
        "clarity": "use a situation-action-result structure and shorter sentences.",
        "relevance": "answer the question asked before adding background.",
        "depth": "add trade-offs, alternatives and one measurable result.",
    }.get(key, "practise out loud.")


def history(user_id: int) -> list[InterviewSession]:
    return (
        InterviewSession.query.filter_by(user_id=user_id)
        .order_by(InterviewSession.created_at.desc())
        .all()
    )
