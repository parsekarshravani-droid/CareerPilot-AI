"""Deterministic, explainable job matching."""

from __future__ import annotations

from app.tools.match_calculator import (
    calculate_match,
    extract_job_requirements,
    parse_experience_requirement,
    parse_job_description,
)
from app.tools.resume_heuristics import analyze_resume_text
from tests.sample_data import SAMPLE_JOB, SAMPLE_RESUME


def _profile():
    return analyze_resume_text(SAMPLE_RESUME).model_dump()


def test_job_description_parsing():
    labels = parse_job_description(SAMPLE_JOB)
    assert labels["title"] == "Python Developer Intern"
    assert labels["company"] == "FinEdge Technologies"
    assert "Mumbai" in labels["location"]
    assert labels["job_type"] == "Internship"
    assert parse_experience_requirement(SAMPLE_JOB) == 1
    assert "AWS" in extract_job_requirements(SAMPLE_JOB)


def test_match_scores_are_bounded_and_explained():
    result = calculate_match(_profile(), SAMPLE_JOB)
    assert 0 <= result.overall_score <= 100
    assert 0 <= result.skill_score <= 100
    assert "Python" in result.matched_skills
    assert "AWS" in result.missing_skills
    assert "skills 55%" in result.explanation
    assert result.recommendations


def test_matching_is_deterministic():
    first = calculate_match(_profile(), SAMPLE_JOB)
    second = calculate_match(_profile(), SAMPLE_JOB)
    assert first.model_dump() == second.model_dump()


def test_unrelated_job_scores_lower_than_relevant_job():
    relevant = calculate_match(_profile(), SAMPLE_JOB)
    unrelated = calculate_match(
        _profile(),
        "Java Developer\nRequired: Java, Spring Boot, Hibernate, Kubernetes, AWS, 8 years of experience.",
        job_title="Senior Java Developer",
        location="Berlin, Germany",
    )
    assert unrelated.overall_score < relevant.overall_score


def test_match_api_persists_result(client, register, seed_resume):
    account = register()
    seed_resume(account["user"]["id"])

    response = client.post(
        "/api/jobs/match",
        json={"description": SAMPLE_JOB},
        headers=account["headers"],
    )
    assert response.status_code == 200, response.get_json()
    payload = response.get_json()
    assert payload["match"]["overall_score"] > 0
    assert payload["job"]["title"] == "Python Developer Intern"

    jobs = client.get("/api/jobs", headers=account["headers"]).get_json()["jobs"]
    assert len(jobs) == 1
    assert jobs[0]["match"]["matched_skills"]

    recommended = client.get("/api/jobs/recommended", headers=account["headers"])
    assert recommended.status_code == 200
    assert len(recommended.get_json()["jobs"]) == 1


def test_match_requires_resume_or_skills(client, register):
    account = register()
    response = client.post(
        "/api/jobs/match",
        json={"description": SAMPLE_JOB},
        headers=account["headers"],
    )
    assert response.status_code == 422


def test_save_job_and_delete(client, register):
    account = register()
    created = client.post(
        "/api/jobs/save",
        json={
            "title": "Backend Intern",
            "company": "Acme",
            "description": "Flask Python SQL REST APIs internship for final year students.",
        },
        headers=account["headers"],
    )
    assert created.status_code == 201
    job_id = created.get_json()["job"]["id"]

    assert client.delete(f"/api/jobs/{job_id}", headers=account["headers"]).status_code == 200
    assert client.get("/api/jobs", headers=account["headers"]).get_json()["jobs"] == []
