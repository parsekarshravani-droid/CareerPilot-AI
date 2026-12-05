"""Deterministic skill-gap and roadmap generation.

Missing skills come from the role taxonomy, and resources are curated. This
runs with or without Gemini, so the feature is always available.
"""

from __future__ import annotations

from ..schemas.pydantic_models import RoadmapTaskPlan, RoadmapWeek, SkillGapReport
from .skill_data import infer_role, required_skills_for_role, resource_for


def normalize_skills(skills: list[str]) -> set[str]:
    return {skill.strip().lower() for skill in skills if skill and skill.strip()}


def analyze_skill_gap(
    candidate_skills: list[str],
    target_role: str,
    weeks: int = 4,
) -> SkillGapReport:
    role = infer_role(target_role)
    required = required_skills_for_role(target_role)
    have = normalize_skills(candidate_skills)

    matched = [skill for skill in required if skill.lower() in have]
    missing = [skill for skill in required if skill.lower() not in have]
    readiness = round(len(matched) / len(required) * 100, 1) if required else 0.0

    weekly_plan = build_weekly_plan(missing, weeks)
    summary = _summary(role, target_role, matched, missing, readiness)

    return SkillGapReport(
        target_role=target_role,
        readiness_score=readiness,
        matched_skills=matched,
        missing_skills=missing,
        priority_skills=missing[:3],
        summary=summary,
        weeks=weekly_plan,
    )


def build_weekly_plan(missing_skills: list[str], weeks: int) -> list[RoadmapWeek]:
    weeks = max(1, min(weeks, 12))
    plan: list[RoadmapWeek] = []

    if not missing_skills:
        skills_cycle = ["System Design", "Data Structures"]
    else:
        skills_cycle = missing_skills

    for week_number in range(1, weeks + 1):
        skill = skills_cycle[(week_number - 1) % len(skills_cycle)]
        resource = resource_for(skill)
        tasks = [
            RoadmapTaskPlan(
                title=f"Study {skill} fundamentals",
                description=(
                    f"Work through the {resource['title']} material and write a one-page "
                    f"summary of the key {skill} concepts in your own words."
                ),
                skill=skill,
                resource_title=resource["title"],
                resource_url=resource["url"],
                estimated_hours=4,
            ),
            RoadmapTaskPlan(
                title=f"Build a mini-project using {skill}",
                description=(
                    f"Create a small, runnable project that uses {skill}. Commit it to GitHub "
                    "with a README explaining the problem, approach and outcome."
                ),
                skill=skill,
                resource_title="GitHub - publish your project",
                resource_url="https://docs.github.com/en/get-started/start-your-journey",
                estimated_hours=6,
            ),
        ]
        if week_number % 2 == 0:
            tasks.append(
                RoadmapTaskPlan(
                    title=f"Explain {skill} out loud",
                    description=(
                        f"Record a 2-minute explanation of {skill} as if in an interview, "
                        "then list the gaps you noticed and revisit them."
                    ),
                    skill=skill,
                    resource_title="Interview practice",
                    resource_url="https://roadmap.sh/",
                    estimated_hours=2,
                )
            )
        plan.append(
            RoadmapWeek(
                week=week_number,
                theme=f"{skill} — learn, build, explain",
                tasks=tasks,
            )
        )
    return plan


def _summary(role: str, target_role: str, matched: list[str], missing: list[str], readiness: float) -> str:
    if not missing:
        return (
            f"You already cover the core {role} requirements. Focus the next weeks on "
            "system design depth, interview practice and portfolio polish."
        )
    return (
        f"For {target_role}, you match {len(matched)} core requirement(s) and are missing "
        f"{len(missing)} ({', '.join(missing[:4])}). Readiness is {readiness:.0f}%. "
        "Each week pairs one skill with a small project so you have evidence to show, "
        "not just theory."
    )
