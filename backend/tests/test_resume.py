"""Resume extraction, heuristic analysis and the upload API."""

from __future__ import annotations

import time

import fitz
from docx import Document

from app.models import Resume
from app.tools.resume_heuristics import analyze_resume_text
from app.tools.resume_parser import extract_text, extract_text_from_docx, extract_text_from_pdf, split_sections
from tests.sample_data import INJECTION_RESUME, SAMPLE_RESUME


def _write_docx(path, text):
    document = Document()
    for line in text.split("\n"):
        document.add_paragraph(line)
    document.save(path)
    return str(path)


def _write_pdf(path, text):
    document = fitz.open()
    page = document.new_page()
    page.insert_textbox(fitz.Rect(50, 50, 560, 780), text, fontsize=9)
    document.save(str(path))
    document.close()
    return str(path)


def test_extract_text_from_docx(tmp_path):
    path = _write_docx(tmp_path / "resume.docx", SAMPLE_RESUME)
    text = extract_text_from_docx(path)
    assert "Priya Sharma" in text
    assert "Python" in text
    assert extract_text(path) == text


def test_extract_text_from_pdf(tmp_path):
    path = _write_pdf(tmp_path / "resume.pdf", SAMPLE_RESUME)
    text = extract_text_from_pdf(path)
    assert len(text) > 100
    assert "Python" in text


def test_split_sections_detects_headings():
    sections = split_sections(SAMPLE_RESUME)
    assert "Python" in sections["skills"]
    assert "Mumbai University" in sections["education"]
    assert "TechNova" in sections["experience"]


def test_heuristic_profile_is_factual():
    profile = analyze_resume_text(SAMPLE_RESUME)
    assert profile.full_name == "Priya Sharma"
    assert profile.email == "priya.sharma@example.com"
    assert "Mumbai" in profile.location

    skills = {skill.lower() for skill in profile.technical_skills}
    assert {"python", "flask", "react", "sql"} <= skills
    assert len(profile.projects) == 2
    assert profile.education and "B.Tech" in profile.education[0].degree
    assert profile.experience and "TechNova" in profile.experience[0].company
    assert profile.certifications
    assert profile.resume_score >= 60
    assert "Projects" not in profile.missing_sections
    assert "Education" not in profile.missing_sections


def test_prompt_injection_in_resume_is_treated_as_text():
    profile = analyze_resume_text(INJECTION_RESUME)
    # Skills are only recognised when literally present in the document.
    assert "Kubernetes" not in profile.technical_skills
    assert "AWS" not in profile.technical_skills
    # The instruction text cannot force a perfect score.
    assert profile.resume_score < 100


def test_upload_endpoint_analyses_in_background(client, register, app, tmp_path):
    account = register()
    path = _write_docx(tmp_path / "upload.docx", SAMPLE_RESUME)

    with open(path, "rb") as handle:
        response = client.post(
            "/api/resume/upload",
            data={"file": (handle, "Priya_Resume.docx")},
            content_type="multipart/form-data",
            headers=account["headers"],
        )

    assert response.status_code == 202, response.get_json()
    payload = response.get_json()
    assert payload["task_id"]
    assert payload["resume"]["status"] == "pending"

    latest_status = None
    for _ in range(50):
        analysis = client.get("/api/resume/analysis", headers=account["headers"])
        latest = analysis.get_json()["latest"]
        latest_status = latest["status"]
        if latest_status in {"ready", "failed"}:
            break
        time.sleep(0.2)

    assert latest_status == "ready", analysis.get_json()
    assert analysis.get_json()["latest"]["analysis"]["technical_skills"]


def test_upload_rejects_wrong_file_type(client, register, tmp_path):
    account = register()
    path = tmp_path / "notes.txt"
    path.write_text("hello")
    with open(path, "rb") as handle:
        response = client.post(
            "/api/resume/upload",
            data={"file": (handle, "notes.txt")},
            content_type="multipart/form-data",
            headers=account["headers"],
        )
    assert response.status_code == 415


def test_resume_ownership_and_deletion(client, register, seed_resume, app):
    owner = register(email="owner@example.com")
    other = register(email="other@example.com")
    resume = seed_resume(owner["user"]["id"])

    forbidden = client.get(f"/api/resume/{resume.id}", headers=other["headers"])
    assert forbidden.status_code == 404

    deleted = client.delete(f"/api/resume/{resume.id}", headers=owner["headers"])
    assert deleted.status_code == 200
    assert Resume.query.count() == 0


def test_education_year_on_separate_line_pdf_layout():
    """PDF extraction puts the year on its own line; this used to crash with a
    pydantic error (end_year became [] instead of a string)."""
    text = SAMPLE_RESUME.split("EDUCATION")[0] + (
        "EDUCATION\nB.E., Computer Engineering\n2028\n"
        "Thakur College of Engineering and Technology\n"
    )
    profile = analyze_resume_text(text)
    assert profile.education
    assert profile.education[0].end_year == "2028"
    assert isinstance(profile.education[0].start_year, str)
