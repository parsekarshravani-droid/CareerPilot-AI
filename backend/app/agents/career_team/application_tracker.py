"""Application Tracking Agent.

Read-only tools bound to the authenticated user. The agent can summarise and
advise, but it can never create, edit or delete an application - those writes
go through validated REST endpoints and explicit user confirmation.
"""

from __future__ import annotations

from .common import SAFETY_PREAMBLE, model_name

INSTRUCTION = f"""You are the Application Tracking Agent for CareerPilot AI.
{SAFETY_PREAMBLE}
You have READ-ONLY access to the signed-in user's applications through tools.
Use them to answer questions about pipeline health, upcoming interviews,
follow-ups and stale applications.

Rules:
- Never claim you changed an application. You cannot.
- When a change is needed, tell the user which tracker button to use.
- Base every number on tool output, never on assumptions.
- Keep answers short and practical.
"""


def build_read_tools(app, user_id: int):
    """Read-only DB tools closed over the authenticated user id.

    The user id is never an LLM-supplied argument, which prevents one user's
    agent from reading another user's data.
    """
    from ...extensions import db
    from ...models import Application
    from ...tools.application_tools import application_stats

    def _apps():
        with app.app_context():
            return (
                db.session.query(Application)
                .filter(Application.user_id == user_id)
                .order_by(Application.updated_at.desc())
                .all()
            )

    def list_applications(status: str = "") -> dict:
        """List the user's applications, optionally filtered by status."""
        rows = []
        for application in _apps():
            if status and application.status.lower() != status.lower():
                continue
            rows.append(
                {
                    "company": application.company,
                    "role": application.role,
                    "status": application.status,
                    "interview_date": application.interview_date.isoformat()
                    if application.interview_date
                    else "",
                    "follow_up_date": application.follow_up_date.isoformat()
                    if application.follow_up_date
                    else "",
                }
            )
        return {"count": len(rows), "applications": rows[:50]}

    def application_summary() -> dict:
        """Return pipeline counts, conversion rates and upcoming interviews."""
        return application_stats(_apps())

    return [list_applications, application_summary]


def build_application_agent(app, user_id: int):
    from google.adk.agents import LlmAgent

    return LlmAgent(
        name="application_tracker",
        model=model_name(),
        description=(
            "Answers questions about the user's job applications using read-only tools. "
            "Cannot modify data."
        ),
        instruction=INSTRUCTION,
        tools=build_read_tools(app, user_id),
    )
