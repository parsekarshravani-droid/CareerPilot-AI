"""Application tracker rules, confirmations and statistics."""

from __future__ import annotations

from app.tools.application_tools import application_stats, validate_transition
from app.utils.errors import ApiError
from app.models import Application


def _create(client, headers, **overrides):
    payload = {
        "company": "FinEdge Technologies",
        "role": "Python Developer Intern",
        "status": "Applied",
        "location": "Mumbai",
        "applied_date": "2026-11-20",
    }
    payload.update(overrides)
    return client.post("/api/applications", json=payload, headers=headers)


def test_create_list_and_validation(client, register):
    account = register()
    created = _create(client, account["headers"])
    assert created.status_code == 201, created.get_json()
    assert created.get_json()["application"]["applied_date"] == "2026-11-20"

    listing = client.get("/api/applications", headers=account["headers"]).get_json()
    assert len(listing["applications"]) == 1
    assert listing["stats"]["total"] == 1

    invalid = _create(client, account["headers"], status="Ghosted")
    assert invalid.status_code == 422


def test_invalid_status_transition_is_blocked(client, register):
    account = register()
    created = _create(client, account["headers"], status="Applied")
    app_id = created.get_json()["application"]["id"]

    response = client.patch(
        f"/api/applications/{app_id}?confirm=true",
        json={"status": "Offer"},
        headers=account["headers"],
    )
    assert response.status_code == 422
    assert "Cannot move" in response.get_json()["error"]


def test_consequential_change_requires_confirmation(client, register):
    account = register()
    created = _create(client, account["headers"], status="Interview")
    app_id = created.get_json()["application"]["id"]

    blocked = client.patch(
        f"/api/applications/{app_id}",
        json={"status": "Offer"},
        headers=account["headers"],
    )
    assert blocked.status_code == 428

    confirmed = client.patch(
        f"/api/applications/{app_id}?confirm=true",
        json={"status": "Offer"},
        headers=account["headers"],
    )
    assert confirmed.status_code == 200
    assert confirmed.get_json()["application"]["status"] == "Offer"


def test_update_dates_and_notes(client, register):
    account = register()
    created = _create(client, account["headers"])
    app_id = created.get_json()["application"]["id"]

    updated = client.patch(
        f"/api/applications/{app_id}",
        json={
            "notes": "Recruiter asked for portfolio",
            "follow_up_date": "2026-12-10",
            "interview_date": "2026-12-12T10:30:00",
        },
        headers=account["headers"],
    )
    assert updated.status_code == 200
    application = updated.get_json()["application"]
    assert application["follow_up_date"] == "2026-12-10"
    assert application["interview_date"].startswith("2026-12-12T10:30")


def test_delete_requires_confirmation(client, register):
    account = register()
    created = _create(client, account["headers"])
    app_id = created.get_json()["application"]["id"]

    assert client.delete(f"/api/applications/{app_id}", headers=account["headers"]).status_code == 428
    assert (
        client.delete(
            f"/api/applications/{app_id}?confirm=true", headers=account["headers"]
        ).status_code
        == 200
    )
    assert Application.query.count() == 0


def test_application_stats_math():
    class Row:
        def __init__(self, status, updated_at=None):
            self.status = status
            self.updated_at = updated_at
            self.interview_date = None
            self.follow_up_date = None
            self.id = 1
            self.company = "Acme"
            self.role = "Intern"

    rows = [Row("Applied"), Row("Applied"), Row("Interview"), Row("Offer"), Row("Rejected")]
    stats = application_stats(rows)
    assert stats["total"] == 5
    assert stats["submitted"] == 5
    assert stats["by_status"]["Applied"] == 2
    assert stats["interview_rate"] == 40.0
    assert stats["offer_rate"] == 20.0


def test_status_transition_helper_rejects_move():
    try:
        validate_transition("Saved", "Offer")
    except ApiError as exc:
        assert exc.status == 422
    else:  # pragma: no cover
        raise AssertionError("Saved -> Offer should be invalid")
