import json

import pandas as pd

from service.document_loader import load_document
from service.quiz_pipeline import (
    chunk_paragraphs,
    generate_quiz,
    generate_quiz_from_chunks,
)
from step3_generate_quiz import TARGET_MIX, select_quiz
from tests.utils import DATA_DIR, DOCS_DIR, sample_markdown

SAMPLE_DOCS = [
    "01_intro_to_ml.md",
    "02_linear_regression.md",
    "03_classification_logistic_regression.md",
    "04_clustering_unsupervised.md",
    "05_neural_networks.md",
]


def _strip_document_id(quiz: dict) -> dict:
    return {key: value for key, value in quiz.items() if key != "document_id"}


def test_chunks_and_quiz_match_saved_artifacts():
    frames = []
    for path in sorted(DOCS_DIR.glob("*.md")):
        title, paragraphs = load_document(path.name, path.read_bytes())
        frames.append(chunk_paragraphs(paragraphs, doc_id=path.stem, doc_title=title))
    chunks = pd.concat(frames, ignore_index=True)

    saved_chunks = pd.read_csv(DATA_DIR / "chunks.csv")
    columns = ["doc_id", "doc_title", "section", "chunk_id", "text", "word_count"]
    assert chunks[columns].equals(saved_chunks[columns])

    result = generate_quiz_from_chunks(chunks, "Machine Learning Study Quiz")
    saved = json.loads((DATA_DIR / "quiz.json").read_text(encoding="utf-8"))
    assert result["question_count"] == len(saved["questions"])
    assert result["difficulty_mix"] == saved["difficulty_mix"]
    for got, expected in zip(result["questions"], saved["questions"]):
        key = result["answer_key"][got["question_id"]]
        assert got["question_id"] == expected["id"]
        assert got["question"] == expected["question"]
        assert got["options"] == expected["options"]
        assert got["difficulty"] == expected["difficulty"]
        assert key["correct_index"] == expected["answer_index"]
        assert key["answer"] == expected["answer"]
        assert key["source_text"] == expected["source_text"]


def _question(cluster: int, tier: str, centrality: float) -> dict:
    return {"cluster": cluster, "difficulty": tier, "centrality": centrality}


def test_fallback_selects_exact_target_mix_from_any_cluster():
    questions = []
    clusters = 4
    tiers = ["hard"] * 4 + ["medium"] * 5 + ["easy"] * 4
    for index, tier in enumerate(tiers):
        questions.append(
            _question(index % clusters, tier, round(1.0 - index * 0.01, 3))
        )
    chosen = select_quiz(questions, 10)
    assert len(chosen) == 10
    assert len({id(q) for q in chosen}) == 10
    mix = {
        tier: sum(1 for q in chosen if q["difficulty"] == tier)
        for tier in ("hard", "medium", "easy")
    }
    assert mix == TARGET_MIX


def test_fallback_with_fewer_questions_does_not_crash():
    tiers = ["hard"] * 2 + ["medium"] * 3 + ["easy"] * 4
    questions = [_question(i % 3, tier, 0.9 - i * 0.01) for i, tier in enumerate(tiers)]
    chosen = select_quiz(questions, min(10, len(questions)))
    assert len(chosen) == 9
    assert len({id(q) for q in chosen}) == 9


def test_select_quiz_primary_path_keeps_one_question_per_cluster():
    questions = []
    tiers = ["easy"] * 3 + ["medium"] * 4 + ["hard"] * 3
    for cluster, tier in enumerate(tiers):
        questions.append(_question(cluster, tier, 0.8))
        other_tier = "medium" if tier != "medium" else "easy"
        questions.append(_question(cluster, other_tier, 0.2))
    chosen = select_quiz(questions, 10)
    assert len(chosen) == 10
    assert len({q["cluster"] for q in chosen}) == 10
    mix = {
        tier: sum(1 for q in chosen if q["difficulty"] == tier)
        for tier in ("hard", "medium", "easy")
    }
    assert mix == TARGET_MIX


def test_single_documents_get_target_mix_when_ten_questions_exist():
    for name in SAMPLE_DOCS[1:]:
        title, paragraphs = load_document(name, sample_markdown(name).encode())
        quiz = generate_quiz(title, paragraphs)
        assert quiz["question_count"] == 10, name
        assert quiz["difficulty_mix"] == TARGET_MIX, name


def test_seed_controls_distractors_and_option_order():
    name = "02_linear_regression.md"
    title, paragraphs = load_document(name, sample_markdown(name).encode())
    first = generate_quiz(title, paragraphs, seed=1)
    again = generate_quiz(title, paragraphs, seed=1)
    other = generate_quiz(title, paragraphs, seed=2)
    assert _strip_document_id(first) == _strip_document_id(again)
    assert [q["question_id"] for q in first["questions"]] == [
        q["question_id"] for q in other["questions"]
    ]
    assert [q["question"] for q in first["questions"]] == [
        q["question"] for q in other["questions"]
    ]
    assert first["questions"] != other["questions"] or first["answer_key"] != other["answer_key"]
