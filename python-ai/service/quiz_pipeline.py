"""In-memory version of steps 1-3: paragraphs -> chunks -> TF-IDF/K-Means ->
cloze questions -> selected quiz. Used by POST /documents/quiz.

The algorithm and constants mirror step2_cluster_questions.py and
step3_generate_quiz.py so an uploaded document goes through the same
quiz pipeline in memory.
"""
from __future__ import annotations

import random
import sys
import uuid
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import silhouette_score
from sklearn.metrics.pairwise import cosine_similarity

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from step1_chunk_documents import split_sentences
from step2_cluster_questions import chunk_complexity
from step3_generate_quiz import (
    NOT_DISTRACTORS,
    QUIZ_SIZE,
    RANDOM_SEED,
    TARGET_MIX,
    TIERS,
    build_idf,
    build_question,
    select_quiz,
)

from .errors import DocumentError
from .gemini_quiz import generate_gemini_quiz

K_RANGE_MIN = 4
K_RANGE_MAX = 10
CANDIDATES_PER_CLUSTER = 2
TOP_CLUSTER_TERMS = 12
MIN_CHUNKS = 8

SHORT_DOCUMENT_MESSAGE = (
    "The document is too short to build a quiz. "
    "Upload a document with more text (at least ~10 sentences)."
)


def chunk_paragraphs(
    paragraphs: list[tuple[str, str]],
    doc_id: str = "uploaded",
    doc_title: str = "",
) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    chunk_id = 0
    for section, text in paragraphs:
        sentences = [
            sentence.strip()
            for sentence in split_sentences(text)
            if len(sentence.strip().split()) >= 6
        ]
        for index in range(0, len(sentences), 2):
            cleaned = " ".join(sentences[index:index + 2]).strip()
            word_count = len(cleaned.split())
            if word_count < 10:
                continue
            chunk_id += 1
            rows.append(
                {
                    "doc_id": doc_id,
                    "doc_title": doc_title,
                    "section": section,
                    "chunk_id": chunk_id,
                    "text": cleaned,
                    "word_count": word_count,
                }
            )
    return pd.DataFrame(rows)


def _choose_k(X, k_values) -> int:
    rows = []
    for k in k_values:
        km = KMeans(n_clusters=k, random_state=RANDOM_SEED, n_init=10).fit(X)
        rows.append(
            {
                "k": k,
                "silhouette": round(float(silhouette_score(X, km.labels_)), 4),
                "min_cluster_size": int(np.bincount(km.labels_).min()),
            }
        )
    metrics = pd.DataFrame(rows)
    valid = metrics[metrics["min_cluster_size"] >= 2]
    if valid.empty:
        raise DocumentError(SHORT_DOCUMENT_MESSAGE, code="document_too_short")
    best_row = valid.sort_values(["silhouette", "k"], ascending=[False, True]).iloc[0]
    return int(best_row["k"])


def _balance_difficulties(questions: list[dict]) -> list[dict]:
    """Re-label tiers by complexity so 3 easy / 4 medium / 3 hard are always available."""
    ordered = sorted(
        questions, key=lambda q: (q["complexity"], q["question_id"])
    )
    total = len(ordered)
    easy_count = TARGET_MIX["easy"]
    hard_count = TARGET_MIX["hard"]
    balanced: list[dict] = []
    for index, question in enumerate(ordered):
        if index < easy_count:
            tier = "easy"
        elif index >= total - hard_count:
            tier = "hard"
        else:
            tier = "medium"
        balanced.append({**question, "difficulty": tier})
    return balanced


def generate_quiz(
    title: str, paragraphs: list[tuple[str, str]], seed: int | None = None
) -> dict:
    gemini_quiz = generate_gemini_quiz(title, paragraphs, seed=seed)
    if gemini_quiz is not None:
        return gemini_quiz

    chunks = chunk_paragraphs(paragraphs, doc_id="uploaded", doc_title=title)
    return generate_quiz_from_chunks(chunks, title, seed=seed)


def generate_quiz_from_chunks(
    chunks: pd.DataFrame, title: str, seed: int | None = None
) -> dict:
    if len(chunks) < MIN_CHUNKS:
        raise DocumentError(SHORT_DOCUMENT_MESSAGE, code="document_too_short")

    vectorizer = TfidfVectorizer(
        stop_words="english",
        sublinear_tf=True,
        ngram_range=(1, 2),
        max_df=0.55,
        min_df=2,
        strip_accents="unicode",
        token_pattern=r"(?u)\b[a-zA-Z][a-zA-Z0-9_-]{2,}\b",
    )
    try:
        X = vectorizer.fit_transform(chunks["text"])
    except ValueError as exc:
        raise DocumentError(
            "The document does not contain enough repeated content to build a quiz.",
            code="quiz_generation_failed",
        ) from exc
    if X.shape[1] < K_RANGE_MIN:
        raise DocumentError(
            "The document does not contain enough repeated content to build a quiz.",
            code="quiz_generation_failed",
        )

    similarity = cosine_similarity(X)
    keep_indexes: list[int] = []
    for index in range(len(chunks)):
        if any(similarity[index, kept] >= 0.92 for kept in keep_indexes):
            continue
        keep_indexes.append(index)
    if len(keep_indexes) != len(chunks):
        chunks = chunks.iloc[keep_indexes].reset_index(drop=True)
        X = X[keep_indexes]

    if len(chunks) < MIN_CHUNKS:
        raise DocumentError(SHORT_DOCUMENT_MESSAGE, code="document_too_short")

    max_k = min(K_RANGE_MAX, len(chunks) // 2)
    if max_k < K_RANGE_MIN:
        raise DocumentError(SHORT_DOCUMENT_MESSAGE, code="document_too_short")
    best_k = _choose_k(X, range(K_RANGE_MIN, max_k + 1))

    km = KMeans(n_clusters=best_k, random_state=RANDOM_SEED, n_init=10).fit(X)
    chunks = chunks.copy()
    chunks["cluster"] = km.labels_
    terms = vectorizer.get_feature_names_out()
    idf_by_term = dict(zip(terms, vectorizer.idf_))
    centrality = cosine_similarity(X, km.cluster_centers_)
    chunks["centrality"] = [float(centrality[i, c]) for i, c in enumerate(km.labels_)]

    cluster_terms: dict[int, set[str]] = {}
    candidate_frames = []
    for cluster in range(best_k):
        cluster_df = chunks[chunks["cluster"] == cluster].sort_values(
            "centrality", ascending=False
        )
        top_terms = terms[
            np.argsort(km.cluster_centers_[cluster])[::-1][:TOP_CLUSTER_TERMS]
        ]
        cluster_terms[cluster] = {str(term) for term in top_terms}
        candidate_frames.append(cluster_df.head(CANDIDATES_PER_CLUSTER))

    candidates = pd.concat(candidate_frames).copy()
    candidates["word_count"] = candidates["text"].str.split().str.len()
    candidates["complexity"] = chunk_complexity(candidates["text"], idf_by_term)
    candidates["difficulty"] = pd.qcut(
        candidates["complexity"].rank(method="first"),
        3,
        labels=["easy", "medium", "hard"],
    ).astype(str)
    bank = candidates.sort_values(
        ["difficulty", "centrality"], ascending=[True, False]
    ).reset_index(drop=True)

    idf = build_idf(chunks)
    vocab_pool = sorted(word for word in idf if word.isalpha() and len(word) >= 4)
    domain_pool = sorted(
        word
        for word in set().union(*cluster_terms.values())
        if word.isalpha() and len(word) >= 4 and word not in NOT_DISTRACTORS
    )
    rng = random.Random(RANDOM_SEED if seed is None else seed)

    questions: list[dict] = []
    ordered = bank.sort_values(["cluster", "centrality"], ascending=[True, False])
    for row in ordered.itertuples(index=False):
        record = row._asdict()
        question = build_question(
            record,
            cluster_terms.get(int(record["cluster"]), set()),
            idf,
            domain_pool,
            vocab_pool,
            rng,
        )
        if question is not None:
            questions.append(question)

    if not questions:
        raise DocumentError(
            "Could not build quiz questions from this document. Try a longer or more detailed document.",
            code="quiz_generation_failed",
        )
    for number, question in enumerate(questions, start=1):
        question["question_id"] = f"Q{number:02d}"

    quiz = select_quiz(questions, min(QUIZ_SIZE, len(questions)))
    difficulty_mix = {
        tier: sum(1 for q in quiz if q["difficulty"] == tier) for tier in TIERS
    }
    if len(questions) >= QUIZ_SIZE and difficulty_mix != TARGET_MIX:
        balanced = _balance_difficulties(questions)
        candidate_quiz = select_quiz(balanced, QUIZ_SIZE)
        candidate_mix = {
            tier: sum(1 for q in candidate_quiz if q["difficulty"] == tier)
            for tier in TIERS
        }
        if candidate_mix == TARGET_MIX:
            quiz = candidate_quiz
            difficulty_mix = candidate_mix
    return {
        "document_id": str(uuid.uuid4()),
        "title": title,
        "question_count": len(quiz),
        "difficulty_mix": difficulty_mix,
        "questions": [
            {
                "question_id": q["question_id"],
                "difficulty": q["difficulty"],
                "question": q["question"],
                "options": list(q["options"]),
            }
            for q in quiz
        ],
        "answer_key": {
            q["question_id"]: {
                "correct_index": int(q["answer_index"]),
                "answer": q["answer"],
                "source_text": q["source_text"],
            }
            for q in quiz
        },
    }
