"""Agent orchestration fallbacks, dashboard and coordinator context."""

from __future__ import annotations

from app.services import agent_service
from app.tools.resume_heuristics import analyze_resume_text
from app.tools.skill_data import extract_skills
from tests.sample_data import INJECTION_RESUME, SAMPLE_JOB, SAMPLE_RESUME


def test_analysis_falls_back_without_api_key(app):
    with app.app_context():
        result = agent_service.analyze_resume(SAMPLE_RESUME, user_id=None)
    assert result["mode"] == "deterministic"
    profile = result["profile"]
    assert "Python" in profile["technical_skills"]
    assert profile["resume_score"] <= 100


def test_agent_output_cannot_invent_skills(app):
    with app.app_context():
        result = agent_service.analyze_resume(INJECTION_RESUME, user_id=None)
    profile = result["profile"]
    recognised = set(extract_skills(INJECTION_RESUME))
    # Every reported skill must be a canonical form of something in the document.
    for skill in profile["technical_skills"]:
        assert skill in recognised, f"Invented skill: {skill}"
    assert "Kubernetes" not in profile["technical_skills"]
    assert "AWS" not in profile["technical_skills"]
    assert profile["resume_score"] < 100


def test_match_service_keeps_deterministic_scores(app, client, register, seed_resume):
    account = register()
    seed_resume(account["user"]["id"])
    baseline_profile = analyze_resume_text(SAMPLE_RESUME).model_dump()

    with app.app_context():
        match, mode = agent_service.match_job_to_profile(
            baseline_profile, SAMPLE_JOB, title="Python Developer Intern"
        )
    assert mode == "deterministic"
    assert match.overall_score > 0
    assert "AWS" in match.missing_skills


def test_coordinator_fallback_returns_actionable_plan(app):
    with app.app_context():
        result = agent_service.coordinate(
            "I need interview preparation and a learning roadmap",
            {
                "profile": {"resume_score": 72},
                "missing_skills": ["Docker", "AWS"],
                "application_stats": {"total": 3, "upcoming_interviews": []},
            },
            user_id=None,
        )
    assert result["mode"] == "deterministic"
    assert result["next_steps"]
    assert "interview_coach" in result["agents_used"]


def test_chat_endpoint_and_logs(client, register, seed_resume):
    account = register()
    seed_resume(account["user"]["id"])

    response = client.post(
        "/api/agents/chat",
        json={"message": "Which jobs should I apply for and what skills am I missing?"},
        headers=account["headers"],
    )
    assert response.status_code == 200, response.get_json()
    payload = response.get_json()
    assert payload["summary"]
    assert payload["context"]["target_role"]

    logs = client.get("/api/agents/logs", headers=account["headers"]).get_json()["logs"]
    assert logs and logs[0]["agent_name"] == "career_coordinator"


def test_dashboard_summary(client, register, seed_resume):
    account = register()
    seed_resume(account["user"]["id"])
    client.post(
        "/api/jobs/match", json={"description": SAMPLE_JOB}, headers=account["headers"]
    )
    client.post(
        "/api/applications",
        json={"company": "FinEdge", "role": "Python Intern", "status": "Applied"},
        headers=account["headers"],
    )

    dashboard = client.get("/api/dashboard", headers=account["headers"])
    assert dashboard.status_code == 200
    payload = dashboard.get_json()
    assert payload["stats"]["applications"] == 1
    assert payload["stats"]["saved_jobs"] == 0
    assert payload["stats"]["resume_score"] >= 60
    assert payload["stats"]["average_match"] > 0
    assert payload["recommended_jobs"]
    assert payload["pipeline"]["Applied"] == 1


def test_health_endpoint(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.get_json()["status"] == "ok"
