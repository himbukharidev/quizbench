import service.gemini_quiz as gemini_quiz


def _payload(count=10):
    questions = []
    difficulties = ["easy"] * 3 + ["medium"] * 4 + ["hard"] * 3
    for index in range(count):
        questions.append({
            "difficulty": difficulties[index],
            "question": f"The _____ concept is question {index + 1}",
            "options": ["alpha", "beta", "gamma", "delta"],
            "correct_index": 1,
            "answer": "beta",
            "source_text": "Source text",
            "explanation": "Beta is the correct answer.",
        })
    return {"questions": questions}


def test_gemini_quiz_accepts_valid_3_4_3_payload():
    quiz = gemini_quiz._valid_quiz(_payload(), "Test Document")
    assert quiz["question_count"] == 10
    assert quiz["difficulty_mix"] == {"easy": 3, "medium": 4, "hard": 3}
    assert quiz["answer_key"]["Q02"]["answer"] == "beta"


def test_gemini_quiz_rejects_wrong_mix():
    payload = _payload()
    payload["questions"][0]["difficulty"] = "medium"
    try:
        gemini_quiz._valid_quiz(payload, "Test Document")
    except ValueError:
        return
    raise AssertionError("Invalid difficulty mix was accepted")


def test_gemini_quiz_rejects_answer_mismatch():
    payload = _payload()
    payload["questions"][0]["answer"] = "gamma"
    try:
        gemini_quiz._valid_quiz(payload, "Test Document")
    except ValueError:
        return
    raise AssertionError("Mismatched answer was accepted")
