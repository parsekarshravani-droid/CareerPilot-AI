from __future__ import annotations

import pytest

from app import create_app
from app.extensions import db as _db
from app.models import Resume, User
from app.tools.resume_heuristics import analyze_resume_text
from app.utils.rate_limit import reset_rate_limits
from tests.sample_data import SAMPLE_RESUME


@pytest.fixture(autouse=True)
def _clear_rate_limit_state():
    reset_rate_limits()
    yield
    reset_rate_limits()


@pytest.fixture()
def app(tmp_path):
    application = create_app(
        "testing",
        overrides={
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'test.db'}",
            "UPLOAD_DIR": str(tmp_path / "uploads"),
            "SECRET_KEY": "test-secret-key",
            "ADK_ENABLED": False,
            "RATE_LIMIT_REQUESTS": 10000,
            "AUTH_TOKEN_TTL_HOURS": 1,
        },
    )
    with application.app_context():
        _db.create_all()
        yield application
        _db.session.remove()
        _db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def register(client):
    def _register(email="priya@example.com", password="Password123", name="Priya Sharma"):
        response = client.post(
            "/api/auth/register",
            json={"email": email, "password": password, "full_name": name},
        )
        assert response.status_code == 201, response.get_json()
        payload = response.get_json()
        return {
            "headers": {"Authorization": f"Bearer {payload['token']}"},
            "user": payload["user"],
            "token": payload["token"],
            "password": password,
            "email": email,
        }
    return _register


@pytest.fixture()
def seed_resume(app):
    def _seed(user_id: int, text: str = SAMPLE_RESUME) -> Resume:
        profile = analyze_resume_text(text)
        resume = Resume(
            user_id=user_id,
            original_filename="resume.pdf",
            stored_filename="resume.pdf",
            storage_path=f"/tmp/{user_id}-resume.pdf",
            file_type="pdf",
            file_size=2048,
            raw_text=text,
            analysis={**profile.model_dump(), "analysis_mode": "deterministic"},
            resume_score=profile.resume_score,
            status="ready",
            is_primary=True,
        )
        _db.session.add(resume)
        _db.session.commit()
        return resume
    return _seed


@pytest.fixture()
def user_id(app):
    return User.query.first().id if User.query.first() else None
