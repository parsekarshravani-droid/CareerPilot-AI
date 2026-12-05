"""ADK entry point.

Run interactively with:

    cd backend
    adk web app/agents/career_team

This module requires ``google-adk`` and ``GOOGLE_API_KEY``. The Flask API
itself does not import it, so the app still boots without either.
"""

from __future__ import annotations

from .coordinator import build_coordinator

root_agent = build_coordinator()
