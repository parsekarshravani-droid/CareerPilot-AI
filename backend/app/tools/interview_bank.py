"""Interview question bank and deterministic answer evaluation.

Evaluation is transparent: correctness, clarity, relevance and depth are
scored with explicit rules, so feedback is reproducible. Gemini can enrich the
feedback, but the score itself is computed here.
"""

from __future__ import annotations

import re

from ..schemas.pydantic_models import (
    AnswerEvaluation,
    InterviewQuestionPlan,
    InterviewQuestionSet,
)
from .skill_data import infer_role

STAR_HINTS = ("situation", "task", "action", "result", "because", "for example", "first", "then", "finally")
FILLER_WORDS = {"um", "uh", "like", "basically", "actually", "stuff", "things", "kind of", "sort of"}

TECHNICAL_BANK: dict[str, list[dict]] = {
    "python developer": [
        {"question": "Explain the difference between a list and a tuple in Python.", "points": ["mutability", "performance", "use cases", "hashable"]},
        {"question": "How does Python's GIL affect multi-threaded programs?", "points": ["global interpreter lock", "threads", "CPU-bound", "I/O-bound", "multiprocessing"]},
        {"question": "What are decorators and when would you use one?", "points": ["higher-order function", "wrapping", "logging", "authentication", "functools.wraps"]},
        {"question": "How do you manage dependencies and virtual environments in a Python project?", "points": ["virtualenv", "requirements.txt", "pinning", "isolation"]},
        {"question": "Explain how a Flask request is handled end to end.", "points": ["WSGI", "routing", "view function", "request context", "response"]},
        {"question": "How would you optimise a slow SQL query in a Flask app?", "points": ["EXPLAIN", "index", "N+1", "pagination", "caching"]},
    ],
    "backend developer": [
        {"question": "Walk me through designing a REST API for a job board.", "points": ["resources", "HTTP verbs", "status codes", "pagination", "authentication", "validation"]},
        {"question": "How do database transactions prevent inconsistent state?", "points": ["ACID", "commit", "rollback", "isolation", "locking"]},
        {"question": "How would you secure an API against common attacks?", "points": ["authentication", "authorization", "rate limiting", "input validation", "SQL injection", "HTTPS"]},
        {"question": "Explain idempotency and why it matters for retries.", "points": ["idempotent", "retry", "duplicate", "PUT", "idempotency key"]},
    ],
    "frontend developer": [
        {"question": "What problem does React's virtual DOM solve?", "points": ["reconciliation", "diffing", "performance", "declarative"]},
        {"question": "Explain the difference between state and props in React.", "points": ["immutable", "parent", "re-render", "ownership"]},
        {"question": "How do you prevent unnecessary re-renders?", "points": ["memo", "useMemo", "useCallback", "keys", "state placement"]},
        {"question": "How do you make a dashboard accessible and responsive?", "points": ["semantic HTML", "ARIA", "keyboard", "contrast", "breakpoints"]},
    ],
    "react developer": [
        {"question": "Explain useEffect and its dependency array.", "points": ["side effect", "dependency", "cleanup", "render cycle"]},
        {"question": "How do you manage global state in a React application?", "points": ["context", "redux", "zustand", "server state", "prop drilling"]},
    ],
    "ai/ml engineer": [
        {"question": "How do you detect and handle overfitting?", "points": ["train/test split", "cross-validation", "regularisation", "dropout", "learning curves"]},
        {"question": "Explain precision, recall and F1 score with an example.", "points": ["true positive", "false positive", "false negative", "trade-off", "imbalanced"]},
        {"question": "Walk me through an end-to-end ML pipeline you would build.", "points": ["data collection", "cleaning", "feature engineering", "training", "evaluation", "deployment", "monitoring"]},
        {"question": "When would you use an LLM agent instead of a classical ML model?", "points": ["unstructured data", "reasoning", "tools", "latency", "cost", "determinism"]},
    ],
    "machine learning engineer": [
        {"question": "How would you serve a model with low latency in production?", "points": ["batching", "caching", "quantisation", "GPU", "monitoring", "drift"]},
    ],
    "java developer": [
        {"question": "Explain the JVM memory model and garbage collection basics.", "points": ["heap", "stack", "GC", "generational", "stop-the-world"]},
        {"question": "What is dependency injection and why use Spring?", "points": ["inversion of control", "bean", "testability", "loose coupling"]},
    ],
    "data analyst": [
        {"question": "How do you validate a dataset before analysis?", "points": ["missing values", "duplicates", "outliers", "data types", "source"]},
        {"question": "Write the SQL to find the second highest salary per department.", "points": ["window function", "dense_rank", "partition by", "subquery"]},
        {"question": "How do you present an insight to a non-technical stakeholder?", "points": ["business impact", "visualisation", "recommendation", "assumptions"]},
    ],
    "devops engineer": [
        {"question": "How would you build a CI/CD pipeline for a Flask + React app?", "points": ["build", "test", "artifacts", "environment", "rollback", "secrets"]},
        {"question": "Explain how containers differ from virtual machines.", "points": ["kernel", "isolation", "image", "startup", "resource"]},
    ],
    "hr": [
        {"question": "Tell me about yourself.", "points": ["present", "relevant skills", "projects", "goal", "concise"]},
        {"question": "Why do you want this role and company?", "points": ["motivation", "company research", "role fit", "growth"]},
        {"question": "Describe a time you handled pressure or a deadline.", "points": ["situation", "action", "result", "learning"]},
        {"question": "What is your biggest weakness and how are you working on it?", "points": ["self-awareness", "specific", "improvement", "result"]},
    ],
    "software engineer": [
        {"question": "How do you decide between an array and a hash map for a problem?", "points": ["time complexity", "lookup", "ordering", "memory", "trade-off"]},
        {"question": "Explain how you would debug a production bug with no reproduction steps.", "points": ["logs", "metrics", "hypothesis", "monitoring", "rollback", "postmortem"]},
        {"question": "How would you design a URL shortener?", "points": ["hashing", "collision", "database", "cache", "redirect", "analytics"]},
    ],
}

HR_BANK = {
    "hr": [
        {"question": "Tell me about yourself.", "points": ["present", "skills", "projects", "goal", "concise"]},
        {"question": "Why should we hire you for this role?", "points": ["skills", "evidence", "fit", "value"]},
        {"question": "Describe a conflict in a team and how you resolved it.", "points": ["situation", "listened", "action", "result", "learning"]},
        {"question": "Where do you see yourself in three years?", "points": ["clarity", "growth", "role", "learning"]},
        {"question": "How do you prioritise multiple deadlines?", "points": ["impact", "urgency", "communication", "plan"]},
        {"question": "Tell me about a failure and what you learned.", "points": ["ownership", "specific", "learning", "improvement"]},
    ]
}

DIFFICULTY_ORDER = {"easy": 0, "medium": 1, "hard": 2}


def _select_bank(role: str) -> list[dict]:
    key = infer_role(role)
    if key in TECHNICAL_BANK:
        return TECHNICAL_BANK[key]
    tokens = (role or "").lower()
    for stack, questions in TECHNICAL_BANK.items():
        if stack in tokens:
            return questions
    return TECHNICAL_BANK["software engineer"]


def generate_questions(
    role: str,
    interview_type: str = "technical",
    difficulty: str = "medium",
    count: int = 5,
    resume_skills: list[str] | None = None,
    job_title: str | None = None,
) -> InterviewQuestionSet:
    count = max(1, min(count, 12))
    technical = _select_bank(job_title or role)
    hr = HR_BANK["hr"]
    prompts: list[InterviewQuestionPlan] = []

    if interview_type in ("technical", "mixed"):
        for index, item in enumerate(technical):
            prompts.append(
                InterviewQuestionPlan(
                    question=item["question"],
                    category=f"technical-{infer_role(role)}",
                    difficulty=difficulty,
                    expected_points=item["points"],
                )
            )
        for skill in (resume_skills or [])[:2]:
            prompts.append(
                InterviewQuestionPlan(
                    question=(
                        f"Your resume lists {skill}. Describe a specific problem you solved with "
                        f"{skill} and the trade-offs you made."
                    ),
                    category="resume-based",
                    difficulty=difficulty,
                    expected_points=["specific example", "your role", "trade-off", "result", skill],
                )
            )
    if interview_type in ("hr", "mixed"):
        for item in hr:
            prompts.append(
                InterviewQuestionPlan(
                    question=item["question"],
                    category="hr",
                    difficulty="easy" if interview_type == "hr" else difficulty,
                    expected_points=item["points"],
                )
            )

    # De-duplicate while preserving order, then trim.
    seen: set[str] = set()
    unique: list[InterviewQuestionPlan] = []
    for prompt in prompts:
        if prompt.question.lower() not in seen:
            seen.add(prompt.question.lower())
            unique.append(prompt)

    if len(unique) < count:
        for item in technical + hr:
            if len(unique) >= count:
                break
            if item["question"].lower() not in seen:
                seen.add(item["question"].lower())
                unique.append(
                    InterviewQuestionPlan(
                        question=item["question"],
                        category="general",
                        difficulty=difficulty,
                        expected_points=item["points"],
                    )
                )
    return InterviewQuestionSet(questions=unique[:count])


def _tokens(text: str) -> set[str]:
    return {token for token in re.findall(r"[a-z0-9+#.]+", (text or "").lower()) if len(token) > 2}


def _keyword_hits(points: list[str], answer_tokens: set[str], raw_answer: str) -> int:
    hits = 0
    lowered = raw_answer.lower()
    for point in points:
        point_tokens = _tokens(point)
        if not point_tokens:
            continue
        matched = sum(1 for token in point_tokens if token in answer_tokens)
        if matched and (matched / len(point_tokens) >= 0.5 or point.lower() in lowered):
            hits += 1
    return hits


def evaluate_answer(question: str, answer: str, expected_points: list[str] | None = None) -> AnswerEvaluation:
    points = expected_points or []
    answer = (answer or "").strip()
    words = re.findall(r"[A-Za-z0-9+#.]+", answer)
    word_count = len(words)
    answer_lower = answer.lower()
    tokens = _tokens(answer)

    # --- relevance: does the answer address the question and the points? ---
    if points:
        hits = _keyword_hits(points, tokens, answer)
        relevance = min(100.0, hits / len(points) * 100)
    else:
        question_tokens = _tokens(question)
        overlap = len(question_tokens & tokens)
        relevance = min(100.0, overlap / max(len(question_tokens), 1) * 100)

    # --- correctness: expected key points covered (deterministic proxy) ---
    if points:
        coverage = _keyword_hits(points, tokens, answer) / len(points)
        correctness = min(100.0, coverage * 100)
    else:
        correctness = min(100.0, relevance * 0.8 + (20 if word_count >= 40 else 0))

    # --- clarity: sentence structure, filler ratio, length sanity ---
    sentences = [s for s in re.split(r"(?<=[.!?])\s+", answer) if s.strip()]
    avg_sentence = word_count / len(sentences) if sentences else 0
    clarity = 60.0
    if sentences:
        if 8 <= avg_sentence <= 28:
            clarity += 15
        if any(marker in answer_lower for marker in STAR_HINTS):
            clarity += 15
        filler_hits = sum(answer_lower.count(filler) for filler in FILLER_WORDS)
        clarity -= min(20, filler_hits * 5)
        if not re.search(r"[.!?]", answer):
            clarity -= 10
    clarity = max(0.0, min(100.0, clarity))

    # --- depth: reasoning length and technical specificity ---
    depth = 20.0
    if word_count >= 40:
        depth += 25
    if word_count >= 90:
        depth += 15
    if word_count >= 150:
        depth += 10
    technical_terms = len(tokens & _TOKEN_POOL)
    depth += min(20, technical_terms * 2)
    if re.search(r"\b\d+(?:\.\d+)?%|\b\d+\s*(?:ms|seconds|users)\b", answer):
        depth += 10
    depth = max(0.0, min(100.0, depth))

    # Very short answers cannot be strong.
    if word_count < 12:
        clarity = min(clarity, 30)
        depth = min(depth, 20)
        correctness = min(correctness, 35)
        relevance = min(relevance, 50)

    overall = round(
        correctness * 0.40 + clarity * 0.20 + relevance * 0.20 + depth * 0.20, 1
    )

    feedback, improved = _feedback(
        points, word_count, correctness, clarity, relevance, depth, answer
    )
    return AnswerEvaluation(
        score=max(0.0, min(overall, 100.0)),
        correctness=round(correctness, 1),
        clarity=round(clarity, 1),
        relevance=round(relevance, 1),
        depth=round(depth, 1),
        feedback=feedback,
        improved_answer=improved,
        follow_up=(
            f"Can you go deeper on {points[0]}?" if points else "Can you give a concrete example?"
        ),
    )


def _feedback(points, word_count, correctness, clarity, relevance, depth, answer) -> tuple[str, str]:
    parts: list[str] = []
    if word_count < 30:
        parts.append(
            f"Your answer was {word_count} words - too short to show reasoning. "
            "Aim for 90-150 words with a concrete example."
        )
    weakest = min(
        (("correctness", correctness), ("relevance", relevance), ("depth", depth), ("clarity", clarity)),
        key=lambda item: item[1],
    )[0]
    if weakest == "correctness" and points:
        parts.append(
            "You missed key concepts: " + ", ".join(points[:3]) + "."
        )
    elif weakest == "relevance":
        parts.append("Stay closer to the question; restate it and answer it directly first.")
    elif weakest == "depth":
        parts.append("Add the why: trade-offs, alternatives you rejected and the measured result.")
    else:
        parts.append("Structure the answer: situation, action, result - short sentences, no filler.")

    if points:
        parts.append("Strong answers would cover: " + "; ".join(points) + ".")
    improved = (
        "Model outline (adapt it to your real experience): "
        + " -> ".join(points[:5])
        + ". State the context, the decision you made, why, and the measurable outcome."
    )
    return " ".join(parts), improved


_TOKEN_POOL = {
    "api", "database", "index", "cache", "test", "performance", "security", "state",
    "component", "function", "model", "data", "training", "query", "server", "client",
    "http", "request", "response", "authentication", "authorization", "transaction",
    "algorithm", "complexity", "memory", "thread", "container", "deployment", "pipeline",
    "accuracy", "precision", "recall", "feature", "validation", "error", "scalability",
}
