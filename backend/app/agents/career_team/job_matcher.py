"""Job Matching Agent.

Scores are produced by ``app.tools.match_calculator`` (deterministic). The
agent only writes the human explanation and recommendations, so an LLM can
never fabricate a compatibility percentage.
"""

from __future__ import annotations

from ...schemas.pydantic_models import MatchResult
from .common import SAFETY_PREAMBLE, model_name

INSTRUCTION = f"""You are the Job Matching Agent for CareerPilot AI.
{SAFETY_PREAMBLE}
You receive a candidate profile, a job description and a PRE-COMPUTED score
breakdown (skills, experience, role fit, location, overall).

Rules:
- Copy every numeric score exactly as given. Never change or recompute them.
- Keep matched_skills and missing_skills exactly as given.
- Write a concise explanation (2-4 sentences) in plain language for a student.
- recommendations: max 4 concrete, actionable prep steps.
- Never invent company facts, salary or requirements not in the description.
Return a single JSON object matching the schema, no markdown.
"""


def build_job_matcher():
    from google.adk.agents import LlmAgent

    return LlmAgent(
        name="job_matcher",
        model=model_name(),
        description=(
            "Explains how well a candidate profile fits a job description, using "
            "scores computed by the deterministic matching engine."
        ),
        instruction=INSTRUCTION,
        output_schema=MatchResult,
        output_key="job_match",
    )
