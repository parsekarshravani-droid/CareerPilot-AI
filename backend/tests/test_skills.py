"""Skill gap analysis, roadmap generation and progress tracking."""

from __future__ import annotations

from app.models import LearningRoadmap
from app.tools.roadmap_builder import analyze_skill_gap


def test_gap_analysis_uses_role_taxonomy():
    report = analyze_skill_gap(
        ["Python", "SQL", "Flask", "Git"], target_role="Python Developer", weeks=3
    )
    assert report.readiness_score > 0
    assert "Python" in report.matched_skills
    assert "Docker" in report.missing_skills
    assert len(report.weeks) == 3
    assert all(week.tasks for week in report.weeks)
    assert all(
        task.resource_url.startswith("https://")
        for week in report.weeks
        for task in week.tasks
    )


def test_full_skill_match_has_high_readiness():
    from app.tools.skill_data import required_skills_for_role

    required = required_skills_for_role("Python Developer")
    report = analyze_skill_gap(required, "Python Developer", weeks=2)
    assert report.missing_skills == []
    assert report.readiness_score == 100.0


def test_roadmap_api_and_task_toggle(client, register, seed_resume):
    account = register()
    seed_resume(account["user"]["id"])

    created = client.post(
        "/api/skills/analyze",
        json={"target_role": "Python Developer", "weeks": 3},
        headers=account["headers"],
    )
    assert created.status_code == 201, created.get_json()
    roadmap = created.get_json()["roadmap"]
    assert roadmap["weeks"]
    assert roadmap["progress"]["total"] > 0

    latest = client.get("/api/skills/roadmap", headers=account["headers"]).get_json()["roadmap"]
    assert latest["id"] == roadmap["id"]

    task_id = roadmap["weeks"][0]["tasks"][0]["id"]
    toggled = client.patch(
        f"/api/skills/tasks/{task_id}",
        json={"completed": True},
        headers=account["headers"],
    )
    assert toggled.status_code == 200
    assert toggled.get_json()["task"]["completed"] is True
    assert toggled.get_json()["progress"]["completed"] == 1

    other = register(email="other@example.com")
    forbidden = client.patch(
        f"/api/skills/tasks/{task_id}",
        json={"completed": False},
        headers=other["headers"],
    )
    assert forbidden.status_code == 404
    assert LearningRoadmap.query.count() == 1


def test_readiness_endpoint(client, register, seed_resume):
    account = register()
    seed_resume(account["user"]["id"])
    response = client.get(
        "/api/skills/readiness?role=Frontend Developer", headers=account["headers"]
    )
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["target_role"] == "Frontend Developer"
    assert payload["required"]
    assert "React" in payload["matched"]


def test_skill_gap_follows_newest_resume(app, client, register):
    """Uploading a different resume must replace the old resume's skills."""
    from app.extensions import db
    from app.models import Resume
    from app.services import resume_service, skill_service

    auth = register()
    uid = auth["user"]["id"]

    def add_resume(skills):
        profile = {"technical_skills": skills, "soft_skills": []}
        resume = Resume(
            user_id=uid, original_filename="r.pdf", stored_filename="r", storage_path="/tmp/x",
            file_type="pdf", raw_text="x", status="ready", analysis=profile, is_primary=False,
        )
        for other in Resume.query.filter_by(user_id=uid).all():
            other.is_primary = False
        resume.is_primary = True
        db.session.add(resume)
        db.session.commit()
        resume_service.sync_user_skills(uid, profile)
        return resume

    first = add_resume(["Python", "Flask", "SQL"])
    ready = skill_service.readiness_for_role(uid, "Python Developer")
    assert "Python" in ready["matched"]

    add_resume(["Java", "Spring Boot", "React"])
    ready = skill_service.readiness_for_role(uid, "Python Developer")
    assert "Python" not in ready["matched"]
    assert "Python" in ready["missing"]

    resume_service.set_primary(uid, first.id)  # switching back restores the skills
    ready = skill_service.readiness_for_role(uid, "Python Developer")
    assert "Python" in ready["matched"]
