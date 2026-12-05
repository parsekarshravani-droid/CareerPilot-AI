"""Validated application-tracker operations.

Status changes are explicit, validated and audited. The LLM may *suggest* a
change but only these functions write to the database, and only after the user
confirms through the UI.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from ..utils.errors import ApiError

STATUSES = ("Saved", "Applied", "Assessment", "Interview", "Offer", "Rejected")

# Allowed forward transitions. Rejection is allowed from any active stage.
TRANSITIONS: dict[str, set[str]] = {
    "Saved": {"Applied", "Rejected"},
    "Applied": {"Assessment", "Interview", "Rejected"},
    "Assessment": {"Interview", "Rejected"},
    "Interview": {"Offer", "Rejected"},
    "Offer": {"Rejected"},
    "Rejected": {"Applied"},
}


def validate_status(status: str) -> str:
    for candidate in STATUSES:
        if candidate.lower() == (status or "").strip().lower():
            return candidate
    raise ApiError(f"Invalid status. Use one of: {', '.join(STATUSES)}", 422)


def validate_transition(current: str, new: str) -> str:
    current = validate_status(current)
    new = validate_status(new)
    if new == current:
        return new
    if new not in TRANSITIONS[current]:
        allowed = ", ".join(sorted(TRANSITIONS[current]))
        raise ApiError(
            f"Cannot move an application from {current} to {new}. Allowed: {allowed}",
            422,
        )
    return new


def next_statuses(current: str) -> list[str]:
    return sorted(TRANSITIONS.get(validate_status(current), set()))


def normalize_date(value) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if isinstance(value, datetime):
        return value.date()
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError as exc:
        raise ApiError("Dates must use YYYY-MM-DD format", 422) from exc


def normalize_datetime(value) -> datetime | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError as exc:
        raise ApiError("Interview date must be an ISO-8601 datetime", 422) from exc
    return parsed


def application_stats(applications: list) -> dict:
    """Aggregate counts, conversion rates and reminders for the dashboard."""
    now = datetime.now(timezone.utc)
    today = now.date()
    counts = {status: 0 for status in STATUSES}
    for application in applications:
        counts[application.status] = counts.get(application.status, 0) + 1

    total = len(applications)
    submitted = total - counts.get("Saved", 0)
    interviews = counts.get("Interview", 0) + counts.get("Offer", 0)
    offers = counts.get("Offer", 0)

    upcoming = []
    follow_ups = []
    stale = []
    for application in applications:
        interview_date = application.interview_date
        if interview_date:
            if interview_date.tzinfo is None:
                interview_date = interview_date.replace(tzinfo=timezone.utc)
            if interview_date >= now:
                upcoming.append(
                    {
                        "id": application.id,
                        "company": application.company,
                        "role": application.role,
                        "interview_date": interview_date.isoformat(),
                    }
                )
        if application.follow_up_date and application.follow_up_date >= today:
            follow_ups.append(
                {
                    "id": application.id,
                    "company": application.company,
                    "role": application.role,
                    "follow_up_date": application.follow_up_date.isoformat(),
                }
            )
        updated = application.updated_at
        if updated and updated.tzinfo is None:
            updated = updated.replace(tzinfo=timezone.utc)
        if (
            application.status == "Applied"
            and updated
            and (now - updated) > timedelta(days=14)
        ):
            stale.append(
                {
                    "id": application.id,
                    "company": application.company,
                    "role": application.role,
                    "days_since_update": (now - updated).days,
                }
            )

    upcoming.sort(key=lambda item: item["interview_date"])
    follow_ups.sort(key=lambda item: item["follow_up_date"])

    return {
        "total": total,
        "by_status": counts,
        "submitted": submitted,
        "response_rate": round((interviews + counts.get("Rejected", 0)) / submitted * 100, 1) if submitted else 0.0,
        "interview_rate": round(interviews / submitted * 100, 1) if submitted else 0.0,
        "offer_rate": round(offers / submitted * 100, 1) if submitted else 0.0,
        "upcoming_interviews": upcoming[:5],
        "follow_ups": follow_ups[:5],
        "stale_applications": stale[:5],
    }
