"""Mock interview flow and deterministic evaluation."""

from __future__ import annotations

from app.tools.interview_bank import evaluate_answer, generate_questions


def test_question_generation_respects_type_and_count():
    questions = generate_questions("Python Developer", "technical", "medium", 4)
    assert len(questions.questions) == 4
    assert all(question.expected_points for question in questions.questions)

    hr_only = generate_questions("Python Developer", "hr", "easy", 3)
    assert len(hr_only.questions) == 3
    assert all(question.category == "hr" for question in hr_only.questions)


def test_evaluation_rewards_specific_answers():
    points = ["mutability", "performance", "hashable", "use cases"]
    question = "Explain the difference between a list and a tuple in Python."
    weak = evaluate_answer(question, "They are both collections.", points)
    strong = evaluate_answer(
        question,
        "A list and a tuple differ mainly in mutability: a list can change while a tuple "
        "is immutable and therefore hashable. Tuples have slightly lower memory overhead "
        "and are a good fit for fixed records, while lists suit collections that change. "
        "Because tuples are hashable they can be used as dictionary keys, and that use case "
        "also affects hashing performance in a lookup table.",
        points,
    )
    assert strong.score > weak.score
    assert weak.score < 50
    assert 0 <= strong.score <= 100
    assert strong.feedback and strong.improved_answer


def test_interview_api_flow(client, register, seed_resume):
    account = register()
    seed_resume(account["user"]["id"])

    started = client.post(
        "/api/interview/start",
        json={
            "role": "Python Developer",
            "interview_type": "technical",
            "difficulty": "medium",
            "question_count": 3,
        },
        headers=account["headers"],
    )
    assert started.status_code == 201, started.get_json()
    session = started.get_json()["session"]
    assert len(session["questions"]) == 3
    # Expected answer points must stay server-side.
    assert "expected_points" not in session["questions"][0]

    question = session["questions"][0]
    answered = client.post(
        "/api/interview/answer",
        json={
            "question_id": question["id"],
            "answer": (
                "A list is mutable, so you can append and remove items. A tuple is immutable "
                "and hashable, which makes it suitable for dictionary keys. Tuples use less "
                "memory, while lists are better when the collection changes."
            ),
        },
        headers=account["headers"],
    )
    assert answered.status_code == 200, answered.get_json()
    payload = answered.get_json()
    assert payload["question"]["score"] is not None
    assert payload["question"]["feedback"]["feedback"]
    assert payload["session"]["answered_count"] == 1

    history = client.get("/api/interview/history", headers=account["headers"]).get_json()
    assert len(history["sessions"]) == 1

    other = register(email="other@example.com")
    assert (
        client.get(
            f"/api/interview/{session['id']}", headers=other["headers"]
        ).status_code
        == 404
    )
