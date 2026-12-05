"""Seed a demo account so the UI can be explored immediately.

Usage (from ``backend/``):
    python -m scripts.seed_demo
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from app import create_app
from app.extensions import db
from app.models import Application, Job, User
from app.services import job_service, resume_service, skill_service
from app.utils.security import hash_password

DEMO_EMAIL = "demo@careerpilot.ai"
DEMO_PASSWORD = "DemoPass123"

DEMO_RESUME = """Priya Sharma
priya.sharma@example.com | +91 9876543210 | Mumbai, India

SUMMARY
Final-year Computer Science student focused on Python development, backend APIs and applied machine learning.

TECHNICAL SKILLS
Python, SQL, Flask, React, JavaScript, Git, Docker, scikit-learn, Pandas, NumPy, REST APIs

EDUCATION
B.Tech in Computer Science, Mumbai University, 2021 - 2025, CGPA: 8.7

PROJECTS
CareerPilot AI: Built a Flask REST API with 12 endpoints and a React dashboard.
Movie Recommender: Developed a scikit-learn recommender using Pandas with 92% top-5 accuracy.

EXPERIENCE
Python Developer Intern at TechNova Solutions, Jun 2024 - Aug 2024
Built REST APIs with Flask and PostgreSQL, reduced response time by 35%.

CERTIFICATIONS
Google Data Analytics Certificate, Coursera, 2024
"""

DEMO_JOB = """Job Title: Python Developer Intern
Company: FinEdge Technologies
Location: Mumbai, India
Job Type: Internship

We are looking for a Python Developer intern with 1 year of experience.
Required skills: Python, Flask, SQL, REST APIs, Docker, AWS, Git.
You will build REST APIs, work with PostgreSQL and collaborate with the frontend team.
"""


def seed_demo() -> str:
    user = User.query.filter_by(email=DEMO_EMAIL).first()
    if user is None:
        user = User(
            email=DEMO_EMAIL,
            password_hash=hash_password(DEMO_PASSWORD),
            full_name="Priya Sharma",
            headline="Final-year CS student | Python & ML",
            location="Mumbai, India",
            target_role="Python Developer",
        )
        db.session.add(user)
        db.session.commit()

    if user.resumes.count() == 0:
        from pathlib import Path

        from app.config import BASE_DIR

        upload_dir = Path(BASE_DIR) / "instance" / "demo"
        upload_dir.mkdir(parents=True, exist_ok=True)
        path = upload_dir / "priya_sharma_resume.pdf"
        path.write_bytes(b"%PDF-1.4\n% CareerPilot demo placeholder\n")

        from app.models import Resume

        resume = Resume(
            user_id=user.id,
            original_filename="Priya_Sharma_Resume.pdf",
            stored_filename=path.name,
            storage_path=str(path),
            file_type="pdf",
            file_size=path.stat().st_size,
            raw_text=DEMO_RESUME,
            status="ready",
            is_primary=True,
        )
        db.session.add(resume)
        db.session.commit()
        resume_service.analyze_resume_record(resume, user.id)

    job = Job.query.filter_by(user_id=user.id, title="Python Developer Intern").first()
    if job is None:
        job = job_service.save_job(
            user.id,
            type(
                "Payload",
                (),
                {
                    "title": "Python Developer Intern",
                    "company": "FinEdge Technologies",
                    "location": "Mumbai, India",
                    "job_type": "Internship",
                    "description": DEMO_JOB,
                    "url": "",
                    "salary_range": "25,000 - 35,000 / month",
                    "source": "seed",
                },
            )(),
        )
        from app.schemas.pydantic_models import MatchJobInput

        job_service.match_job(user.id, MatchJobInput(job_id=job.id))

    if not user.roadmaps.count():
        skill_service.analyze(user.id, "Python Developer", weeks=4)

    if user.applications.count() == 0:
        today = date.today()
        for company, role, status, days in (
            ("FinEdge Technologies", "Python Developer Intern", "Applied", 4),
            ("Nimbus Analytics", "Data Analyst Intern", "Interview", 9),
            ("Orbit Labs", "Backend Developer", "Assessment", 2),
            ("Bluewave AI", "ML Intern", "Rejected", 21),
        ):
            db.session.add(
                Application(
                    user_id=user.id,
                    company=company,
                    role=role,
                    status=status,
                    location="Mumbai, India",
                    applied_date=today - timedelta(days=days),
                    interview_date=datetime.now(timezone.utc) + timedelta(days=3)
                    if status == "Interview"
                    else None,
                    follow_up_date=today + timedelta(days=5),
                )
            )
        db.session.commit()

    return f"Demo account ready -> {DEMO_EMAIL} / {DEMO_PASSWORD}"


if __name__ == "__main__":
    app = create_app()
    with app.app_context():
        print(seed_demo())
