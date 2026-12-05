"""Authentication, authorization and account deletion."""

from __future__ import annotations

from app.models import User


def test_register_login_and_me(client):
    response = client.post(
        "/api/auth/register",
        json={"email": "Student@Example.com", "password": "Password123", "full_name": "Riya Verma"},
    )
    assert response.status_code == 201
    payload = response.get_json()
    assert payload["token"]
    assert payload["user"]["email"] == "student@example.com"
    assert "password_hash" not in payload["user"]

    login = client.post(
        "/api/auth/login",
        json={"email": "student@example.com", "password": "Password123"},
    )
    assert login.status_code == 200
    token = login.get_json()["token"]

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.get_json()["user"]["full_name"] == "Riya Verma"


def test_duplicate_email_is_rejected(client, register):
    register()
    response = client.post(
        "/api/auth/register",
        json={"email": "priya@example.com", "password": "Password123", "full_name": "Copy Cat"},
    )
    assert response.status_code == 409


def test_wrong_password_and_unknown_user_share_message(client, register):
    register()
    wrong = client.post(
        "/api/auth/login",
        json={"email": "priya@example.com", "password": "WrongPass123"},
    )
    unknown = client.post(
        "/api/auth/login",
        json={"email": "nobody@example.com", "password": "Password123"},
    )
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.get_json()["error"] == unknown.get_json()["error"]


def test_protected_routes_require_token(client):
    assert client.get("/api/dashboard").status_code == 401
    assert client.get("/api/resume/analysis").status_code == 401
    assert (
        client.get("/api/dashboard", headers={"Authorization": "Bearer not-a-token"}).status_code
        == 401
    )


def test_validation_errors_are_structured(client):
    response = client.post(
        "/api/auth/register",
        json={"email": "not-an-email", "password": "short", "full_name": "A"},
    )
    assert response.status_code == 422
    details = response.get_json()["details"]
    assert {item["field"] for item in details} >= {"email", "password"}


def test_profile_update_and_password_change(client, register):
    account = register()
    headers = account["headers"]

    updated = client.patch(
        "/api/auth/profile",
        json={"headline": "Backend developer", "location": "Mumbai"},
        headers=headers,
    )
    assert updated.status_code == 200
    assert updated.get_json()["user"]["headline"] == "Backend developer"

    changed = client.post(
        "/api/auth/password",
        json={"current_password": account["password"], "new_password": "NewPassword123"},
        headers=headers,
    )
    assert changed.status_code == 200
    assert (
        client.post(
            "/api/auth/login",
            json={"email": account["email"], "password": "NewPassword123"},
        ).status_code
        == 200
    )


def test_account_deletion_requires_password_and_confirm(client, register, app):
    account = register()
    missing_confirm = client.delete(
        "/api/auth/account", json={"password": account["password"]}, headers=account["headers"]
    )
    assert missing_confirm.status_code == 428

    deleted = client.delete(
        "/api/auth/account",
        json={"confirm": "DELETE", "password": account["password"]},
        headers=account["headers"],
    )
    assert deleted.status_code == 200
    assert User.query.count() == 0
