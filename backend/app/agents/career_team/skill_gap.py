"""Skill Gap Analysis Agent.

Produces a weekly roadmap. URLs are sanitised afterwards against the curated
resource list, so the agent cannot send students to invented links.
"""

from __future__ import annotations

from ...schemas.pydantic_models import SkillGapReport
from .common import SAFETY_PREAMBLE, model_name

INSTRUCTION = f"""You are the Skill Gap Analyst for CareerPilot AI.
{SAFETY_PREAMBLE}
Given a target role, the candidate's current skills and the role's required
skills, produce:
- readiness_score (0-100) = matched required skills / total required skills
- matched_skills, missing_skills (from the provided requirement list only)
- priority_skills (the 3 highest-impact gaps)
- summary: 2-3 sentences, honest and encouraging
- weeks[]: a weekly plan. Each week has week number, a theme, and 2-3 tasks.
  Each task has title, description, skill, resource_title, resource_url
  (use ONLY the provided curated resources) and estimated_hours (1-20).

Rules:
- Do not add skills that are neither in the candidate list nor the requirement list.
- Tasks must pair learning with a small buildable project.
Return a single JSON object matching the schema, no markdown.
"""


def build_skill_gap_agent():
    from google.adk.agents import LlmAgent

    return LlmAgent(
        name="skill_gap_analyst",
        model=model_name(),
        description=(
            "Compares the candidate's skills with a target role and builds a weekly "
            "learning roadmap with curated resources."
        ),
        instruction=INSTRUCTION,
        output_schema=SkillGapReport,
        output_key="skill_gap_report",
    )
