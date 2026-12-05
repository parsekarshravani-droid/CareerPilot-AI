"""Resume Analyst Agent (Google ADK LlmAgent).

The LLM extracts a structured profile validated by ``CandidateProfile``.
The deterministic extractor remains the fallback and the score authority.
"""

from __future__ import annotations

from ...schemas.pydantic_models import CandidateProfile
from .common import SAFETY_PREAMBLE, model_name

INSTRUCTION = f"""You are the Resume Analyst for CareerPilot AI.
{SAFETY_PREAMBLE}
Extract only what the resume actually states. Build a candidate profile with:
full_name, email, phone, location, headline, summary, total_experience_years,
education[], technical_skills[], soft_skills[], projects[], experience[],
certifications[], missing_sections[], strengths[], weaknesses[],
improvement_suggestions[] and resume_score (0-100).

Rules:
- technical_skills must be concrete technologies, tools and languages.
- total_experience_years: sum documented internship/work durations only.
- missing_sections: standard sections the resume lacks.
- strengths/weaknesses must be evidence-based, not generic praise.
- resume_score reflects completeness and clarity, never the candidate's worth.
Return a single JSON object matching the schema, with no markdown.
"""


def build_resume_analyst():
    """Construct the ADK agent. Import stays local so the app runs without ADK."""
    from google.adk.agents import LlmAgent

    return LlmAgent(
        name="resume_analyst",
        model=model_name(),
        description=(
            "Extracts a structured, factual candidate profile from resume text and "
            "suggests resume improvements."
        ),
        instruction=INSTRUCTION,
        output_schema=CandidateProfile,
        output_key="resume_profile",
    )
