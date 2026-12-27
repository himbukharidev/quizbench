import pytest
from fastapi.testclient import TestClient

import service.main as main_module
from service.main import app
from tests.utils import (
    make_deck_pdf,
    make_docx,
    make_pdf,
    markdown_to_lines,
    plain_text,
    sample_markdown,
)

SAMPLE_DOCS = [
    "01_intro_to_ml.md",
    "02_linear_regression.md",
    "03_classification_logistic_regression.md",
    "04_clustering_unsupervised.md",
    "05_neural_networks.md",
]
TARGET_MIX = {"hard": 3, "medium": 4, "easy": 3}
VALID_FEATURES = {
    "score_pct": 50.0,
    "weighted_score": 0.35,
    "easy_accuracy": 1.0,
    "medium_accuracy": 0.5,
    "hard_accuracy": 0.0,
    "missed_easy": 0,
    "avg_time_sec": 32.53,
}


def upload(client, filename, data, content_type="application/octet-stream", seed=None):
    params = {} if seed is None else {"seed": seed}
    return client.post(
        "/documents/quiz",
        files={"file": (filename, data, content_type)},
        params=params,
    )


def quiz_for(client, name="02_linear_regression.md"):
    response = upload(client, name, sample_markdown(name).encode())
    assert response.status_code == 200, response.text
    return response.json()


def build_attempts(quiz, correct_ids, times_by_tier):
    answers = []
    for question in quiz["questions"]:
        correct_index = quiz["answer_key"][question["question_id"]]["correct_index"]
        selected = (
            correct_index
            if question["question_id"] in correct_ids
            else (correct_index + 1) % 4
        )
        answers.append(
            {
                "question_id": question["question_id"],
                "difficulty": question["difficulty"],
                "correct_index": correct_index,
                "selected_index": selected,
                "time_sec": times_by_tier[question["difficulty"]],
            }
        )
    return {"answers": answers}


def test_health_and_model_info(client):
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["model_loaded"] is True
    assert health.json()["model_name"] == "neural_network"

    info = client.get("/model/info").json()
    assert info["model_loaded"] is True
    assert info["hidden_layers"] == [64, 32, 16, 8]
    assert info["architecture"]["input_units"] == 7
    assert info["architecture"]["output_units"] == 3
    assert info["architecture"]["hidden_activation"] == "sigmoid"
    assert info["architecture"]["output_activation"] == "softmax"
    assert info["architecture"]["optimizer"] == "adam"
    assert info["parameter_count"] == 3283
    assert info["test_metrics"]["selected_model"] == "neural_network"
    neural_net = info["test_metrics"]["results"]["neural_network"]
    assert neural_net["accuracy"] == 0.9892
    assert neural_net["macro_f1"] == 0.9891
    assert neural_net["labels"] == ["Fail", "Average", "Top"]
    assert len(neural_net["confusion_matrix"]) == 3
    assert neural_net["report"]["Fail"]["precision"] > 0.98
    assert neural_net["report"]["accuracy"] > 0.98
    assert info["class_counts"] == {"Top": 2035, "Average": 1988, "Fail": 1977}
    assert info["cross_validation"]["results"]["neural_network"]["accuracy_mean"] > 0.95
    assert {"all_features", "without_avg_time_sec", "score_pct_only"} <= set(
        info["ablation"]
    )
    benchmarks = {item["key"]: item for item in info["real_benchmarks"]}
    assert benchmarks["uci_student_performance"]["accuracy"] == 0.8612
    assert benchmarks["oulad"]["accuracy"] == 0.8825
    assert benchmarks["oulad"]["selected_model"] == "random_forest"


def test_markdown_uploads_generate_quiz_without_leaking_answers(client):
    for index, name in enumerate(SAMPLE_DOCS):
        response = upload(client, name, sample_markdown(name).encode(), "text/markdown")
        assert response.status_code == 200, response.text
        body = response.json()
        assert 8 <= body["question_count"] <= 10
        ids = [q["question_id"] for q in body["questions"]]
        assert set(ids) == set(body["answer_key"])
        assert len(set(ids)) == len(ids)
        for question in body["questions"]:
            assert set(question) == {"question_id", "difficulty", "question", "options"}
            assert "_____" in question["question"]
            assert len(question["options"]) == 4
            assert len(set(question["options"])) == 4
            assert question["difficulty"] in {"easy", "medium", "hard"}
        if body["question_count"] == 10:
            assert body["difficulty_mix"] == TARGET_MIX
        elif index == 0:
            assert body["question_count"] == 9


def test_txt_docx_pdf_uploads(client):
    response = upload(
        client,
        "linear_notes.txt",
        plain_text(sample_markdown("02_linear_regression.md")),
        "text/plain",
    )
    assert response.status_code == 200, response.text
    assert response.json()["title"] == "Linear Regression"

    response = upload(
        client,
        "neural_networks.docx",
        make_docx(sample_markdown("05_neural_networks.md")),
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
    assert response.status_code == 200, response.text
    assert response.json()["title"] == "Neural Networks Basics"

    response = upload(
        client,
        "intro_ml.pdf",
        make_pdf(markdown_to_lines(sample_markdown("01_intro_to_ml.md"))),
        "application/pdf",
    )
    assert response.status_code == 200, response.text
    assert response.json()["title"] == "Introduction to Machine Learning"
    assert response.json()["question_count"] >= 8


def test_slide_deck_pdf_upload(client):
    slides = [
        ["Neural Networks Basics", "A simple guide to neural networks"],
        [
            "What Is a Neural Network?",
            "- A neural network is a model inspired by the brain.",
            "- The model is built from layers of connected neurons.",
            "- Each neuron takes inputs and applies an activation function.",
            "- The network learns by adjusting weights to reduce the error.",
            "2",
        ],
        [
            "Training a Neural Network",
            "- Training repeats a forward pass and backpropagation.",
            "- The loss measures how far the prediction is from the target.",
            "- An optimizer updates the weights using the gradients.",
            "- The learning rate controls the size of each weight update.",
            "3",
        ],
        [
            "Overfitting and Regularization",
            "- Overfitting happens when a network memorizes the training data.",
            "- Regularization penalizes large weights to simplify the model.",
            "- Dropout disables random neurons during training.",
            "- Early stopping halts training when validation performance stops improving.",
            "4",
        ],
        [
            "Layers and Activation Functions",
            "- The input layer receives the features of an example.",
            "- Hidden layers transform inputs into useful representations.",
            "- The output layer produces a probability for each class.",
            "- Common activation functions include sigmoid, tanh, and ReLU.",
            "- Sigmoid squashes values between zero and one.",
            "5",
        ],
        [
            "Evaluation and Testing",
            "- A test set estimates performance on unseen examples.",
            "- Accuracy counts the share of correct predictions.",
            "- A confusion matrix shows which classes are confused.",
            "- Precision and recall describe errors for each class.",
            "6",
        ],
        [
            "Summary",
            "- Neural networks learn weights from data by reducing a loss.",
            "- Regularization keeps the model from overfitting.",
            "- Always evaluate the final model on a separate test set.",
            "- Deep learning extends these ideas with many hidden layers.",
            "7",
        ],
    ]
    response = upload(
        client, "lecture_slides.pdf", make_deck_pdf(slides), "application/pdf"
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["title"] == "Neural Networks Basics"
    assert body["question_count"] == 10
    assert body["difficulty_mix"] == TARGET_MIX
    for question in body["questions"]:
        assert "_____" in question["question"]
        assert "\u2022" not in question["question"]
        assert not question["question"].startswith("- ")
        assert set(question) == {"question_id", "difficulty", "question", "options"}


def test_seed_parameter_changes_retake(client):
    data = sample_markdown("02_linear_regression.md").encode()
    first = upload(client, "linear.md", data, seed=1).json()
    again = upload(client, "linear.md", data, seed=1).json()
    other = upload(client, "linear.md", data, seed=2).json()
    strip = lambda body: {k: v for k, v in body.items() if k != "document_id"}
    assert strip(first) == strip(again)
    assert strip(first) != strip(other)
    assert [q["question_id"] for q in first["questions"]] == [
        q["question_id"] for q in other["questions"]
    ]


def test_upload_error_cases(client, monkeypatch):
    response = upload(client, "virus.exe", b"MZ")
    assert response.status_code == 415
    assert response.json()["error"]["code"] == "unsupported_file_type"

    response = upload(client, "empty.md", b"")
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_document"

    response = upload(client, "short.md", b"# Tiny\n## Intro\nOne sentence. Two only.")
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "document_too_short"

    response = upload(client, "broken.pdf", b"not a pdf")
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_document"

    monkeypatch.setattr(main_module, "MAX_FILE_BYTES", 10)
    response = upload(client, "over.md", sample_markdown("02_linear_regression.md").encode())
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "file_too_large"


def test_attempts_all_correct_predicts_top(client):
    quiz = quiz_for(client)
    all_ids = {q["question_id"] for q in quiz["questions"]}
    payload = build_attempts(
        quiz, all_ids, {"easy": 18, "medium": 25, "hard": 35}
    )
    response = client.post("/attempts", json=payload)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["total_questions"] == 10
    assert body["correct_count"] == 10
    assert body["wrong_count"] == 0
    assert body["score_pct"] == 100.0
    assert body["predicted_class"] == "Top"
    assert set(body["probabilities"]) == {"Fail", "Average", "Top"}
    assert len(body["results"]) == 10


def test_attempts_all_wrong_predicts_fail(client):
    quiz = quiz_for(client)
    payload = build_attempts(quiz, set(), {"easy": 35, "medium": 45, "hard": 60})
    body = client.post("/attempts", json=payload).json()
    assert body["correct_count"] == 0
    assert body["wrong_count"] == 10
    assert body["score_pct"] == 0.0
    assert body["predicted_class"] == "Fail"


def test_attempts_mixed_features_and_average(client):
    quiz = quiz_for(client)
    easy_ids = {
        q["question_id"] for q in quiz["questions"] if q["difficulty"] == "easy"
    }
    medium_ids = [
        q["question_id"] for q in quiz["questions"] if q["difficulty"] == "medium"
    ]
    payload = build_attempts(
        quiz,
        easy_ids | set(medium_ids[:2]),
        {"easy": 22, "medium": 32, "hard": 45},
    )
    body = client.post("/attempts", json=payload).json()
    assert body["correct_count"] == 5
    assert body["wrong_count"] == 5
    assert body["features"] == {
        "score_pct": 50.0,
        "weighted_score": 0.35,
        "easy_accuracy": 1.0,
        "medium_accuracy": 0.5,
        "hard_accuracy": 0.0,
        "missed_easy": 0,
        "avg_time_sec": 32.9,
    }
    assert body["score_pct"] == 50.0
    assert body["weighted_score"] == 0.35
    assert body["avg_time_sec"] == 32.9
    assert body["predicted_class"] == "Average"
    assert all(
        set(result) == {"question_id", "correct", "correct_index", "selected_index"}
        for result in body["results"]
    )


def test_attempts_unanswered_counts_wrong(client):
    quiz = quiz_for(client)
    easy_ids = {
        q["question_id"] for q in quiz["questions"] if q["difficulty"] == "easy"
    }
    payload = build_attempts(
        quiz, easy_ids, {"easy": 22, "medium": 32, "hard": 45}
    )
    target = next(
        q["question_id"] for q in quiz["questions"] if q["difficulty"] == "easy"
    )
    for item in payload["answers"]:
        if item["question_id"] == target:
            item["selected_index"] = None
    body = client.post("/attempts", json=payload).json()
    result = next(r for r in body["results"] if r["question_id"] == target)
    assert result["correct"] is False
    assert result["selected_index"] is None
    assert body["correct_count"] == 2
    assert body["features"]["missed_easy"] == 1
    assert body["features"]["easy_accuracy"] == 0.667


def test_attempts_validation_errors(client):
    base = {
        "question_id": "Q01",
        "difficulty": "easy",
        "correct_index": 0,
        "selected_index": 1,
        "time_sec": 10,
    }
    payloads = [
        {"answers": []},
        {"answers": [dict(base, difficulty="impossible")]},
        {"answers": [dict(base, selected_index=4)]},
        {"answers": [dict(base, extra_field=1)]},
        {"unexpected": True},
    ]
    for payload in payloads:
        response = client.post("/attempts", json=payload)
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "validation_error"


def test_predict_endpoint_and_validation(client):
    response = client.post("/predict", json=VALID_FEATURES)
    assert response.status_code == 200
    assert response.json()["label"] == "Average"
    assert set(response.json()["probabilities"]) == {"Fail", "Average", "Top"}

    response = client.post("/predict", json=dict(VALID_FEATURES, easy_accuracy=5.0))
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert error["details"][0]["field"] == "easy_accuracy"


def test_http_404_and_unexpected_500(client):
    response = client.get("/no-such-route")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "http_error"

    if not any(getattr(route, "path", None) == "/_test_boom" for route in app.routes):

        @app.get("/_test_boom")
        def boom():
            raise RuntimeError("simulated crash")

    with TestClient(app, raise_server_exceptions=False) as crashing_client:
        response = crashing_client.get("/_test_boom")
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_server_error"


def test_model_not_loaded_returns_503(client, monkeypatch):
    monkeypatch.setattr(main_module.model_state, "bundle", None)
    response = client.post("/predict", json=VALID_FEATURES)
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "model_not_loaded"

    payload = {
        "answers": [
            {
                "question_id": "Q01",
                "difficulty": "easy",
                "correct_index": 0,
                "selected_index": 0,
                "time_sec": 10,
            }
        ]
    }
    response = client.post("/attempts", json=payload)
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "model_not_loaded"


def test_api_key_enforcement(client, monkeypatch):
    monkeypatch.setattr(main_module, "SERVICE_API_KEY", "test-secret")
    assert client.get("/health").status_code == 200
    assert client.get("/model/info").status_code == 200

    response = client.post("/predict", json=VALID_FEATURES)
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "http_error"

    response = client.post(
        "/predict", json=VALID_FEATURES, headers={"X-API-Key": "wrong"}
    )
    assert response.status_code == 401

    response = client.post(
        "/predict", json=VALID_FEATURES, headers={"X-API-Key": "test-secret"}
    )
    assert response.status_code == 200
    assert response.json()["label"] == "Average"

    response = upload(client, "02_linear_regression.md", sample_markdown("02_linear_regression.md").encode())
    assert response.status_code == 401
