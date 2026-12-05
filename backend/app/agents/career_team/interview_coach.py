"""Interview Preparation Agent: question generation + answer evaluation."""

from __future__ import annotations

from ...schemas.pydantic_models import AnswerEvaluation, InterviewQuestionSet
from .common import SAFETY_PREAMBLE, model_name

QUESTION_INSTRUCTION = f"""You are the Interview Preparation Agent for CareerPilot AI.
{SAFETY_PREAMBLE}
Generate realistic interview questions for the requested role, interview type
(technical / hr / mixed), difficulty and count.

Rules:
- technical questions must match the role's actual stack.
- Include 1-2 questions grounded in the candidate's listed resume skills.
- expected_points: 3-6 short concepts a strong answer must cover.
- No duplicate questions, no trivia, no questions about protected characteristics.
Return JSON: {{"questions": [{{"question", "category", "difficulty", "expected_points"}}]}}
with no markdown.
"""

EVALUATION_INSTRUCTION = """You are an interview answer evaluator for CareerPilot AI.
Score the candidate answer on correctness, clarity, relevance and depth (0-100
each) and give an overall score (0-100) with constructive feedback.

Rules:
- Judge only the answer, never the person.
- Be specific: name what was missing or strong.
- improved_answer is a MODEL OUTLINE the candidate can adapt; never invent
  experience they did not claim.
- If the answer is off-topic or too short, score it low and say why.
Return JSON: {"score","correctness","clarity","relevance","depth","feedback",
"improved_answer","follow_up"} with no markdown.
"""


def build_question_generator():
    from google.adk.agents import LlmAgent

    return LlmAgent(
        name="interview_coach",
        model=model_name(),
        description="Generates role-specific technical and HR interview questions.",
        instruction=QUESTION_INSTRUCTION,
        output_schema=InterviewQuestionSet,
        output_key="interview_questions",
    )


def build_answer_evaluator():
    from google.adk.agents import LlmAgent

    return LlmAgent(
        name="interview_evaluator",
        model=model_name(),
        description="Evaluates mock-interview answers and gives structured feedback.",
        instruction=EVALUATION_INSTRUCTION,
        output_schema=AnswerEvaluation,
        output_key="answer_evaluation",
    )
