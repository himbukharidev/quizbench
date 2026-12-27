"""Step 2: TF-IDF + K-Means over chunks, then select and tier quiz questions.

Question selection:
  - chunks are clustered with K-Means (K chosen by silhouette score)
  - the chunks closest to a cluster centroid are the most representative/important
  - the selected chunks are tiered into easy / medium / hard by complexity:
    sentence length + mean IDF of the words in the sentence
"""
from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import silhouette_score
from sklearn.metrics.pairwise import cosine_similarity

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
CHUNKS_PATH = DATA_DIR / "chunks.csv"
QUESTION_BANK_PATH = DATA_DIR / "question_bank.csv"
CLUSTER_SUMMARY_PATH = DATA_DIR / "cluster_summary.csv"
METRICS_PATH = DATA_DIR / "k_selection.csv"

RANDOM_STATE = 42
K_RANGE = range(4, 11)
CANDIDATES_PER_CLUSTER = 2
WORD_RE = re.compile(r"[a-zA-Z][a-zA-Z\-]+")


def choose_k(X, k_range) -> tuple[int, pd.DataFrame]:
    rows = []
    for k in k_range:
        km = KMeans(n_clusters=k, random_state=RANDOM_STATE, n_init=10).fit(X)
        rows.append(
            {
                "k": k,
                "silhouette": round(float(silhouette_score(X, km.labels_)), 4),
                "inertia": round(float(km.inertia_), 2),
                "min_cluster_size": int(np.bincount(km.labels_).min()),
            }
        )
    metrics = pd.DataFrame(rows)
    print("K selection (TF-IDF -> K-Means):")
    print(metrics.to_string(index=False))
    valid = metrics[metrics["min_cluster_size"] >= 2]
    best_row = valid.sort_values(["silhouette", "k"], ascending=[False, True]).iloc[0]
    return int(best_row["k"]), metrics


def chunk_complexity(texts: pd.Series, idf_by_term: dict[str, float]) -> pd.Series:
    word_counts = texts.apply(lambda t: len(t.split()))
    avg_idfs = texts.apply(
        lambda t: float(
            np.mean([idf_by_term[w] for w in WORD_RE.findall(t.lower()) if w in idf_by_term])
            if any(w in idf_by_term for w in WORD_RE.findall(t.lower()))
            else 0.0
        )
    )

    def zscores(series: pd.Series) -> pd.Series:
        std = series.std(ddof=0)
        return (series - series.mean()) / std if std else series * 0.0

    return 0.5 * zscores(word_counts) + 0.5 * zscores(avg_idfs)


def main() -> None:
    df = pd.read_csv(CHUNKS_PATH)

    vectorizer = TfidfVectorizer(
        stop_words="english",
        sublinear_tf=True,
        max_df=0.5,
        min_df=2,
    )
    X = vectorizer.fit_transform(df["text"])
    print(f"chunks: {len(df)} | vocab: {X.shape[1]} | docs: {df['doc_id'].nunique()}\n")

    best_k, metrics = choose_k(X, K_RANGE)
    metrics.to_csv(METRICS_PATH, index=False)
    print(f"\nselected K = {best_k}")

    km = KMeans(n_clusters=best_k, random_state=RANDOM_STATE, n_init=10).fit(X)
    df["cluster"] = km.labels_
    terms = vectorizer.get_feature_names_out()
    idf_by_term = dict(zip(terms, vectorizer.idf_))

    centrality = cosine_similarity(X, km.cluster_centers_)
    df["centrality"] = [float(centrality[i, c]) for i, c in enumerate(km.labels_)]

    summary_rows = []
    candidate_frames = []
    for c in range(best_k):
        cluster_df = df[df["cluster"] == c].sort_values("centrality", ascending=False)
        top_terms = terms[np.argsort(km.cluster_centers_[c])[::-1][:12]]
        summary_rows.append(
            {
                "cluster": c,
                "size": len(cluster_df),
                "top_terms": ", ".join(top_terms),
                "most_central_chunk": cluster_df.iloc[0]["text"],
            }
        )
        candidate_frames.append(cluster_df.head(CANDIDATES_PER_CLUSTER))

    summary = pd.DataFrame(summary_rows)
    summary.to_csv(CLUSTER_SUMMARY_PATH, index=False)

    print(f"\nClusters (K={best_k}):")
    for row in summary.itertuples(index=False):
        short_terms = ", ".join(row.top_terms.split(", ")[:5])
        print(f"  cluster {row.cluster} (n={row.size:2d}) terms: {short_terms}")

    candidates = pd.concat(candidate_frames).copy()
    candidates["word_count"] = candidates["text"].str.split().str.len()
    candidates["complexity"] = chunk_complexity(candidates["text"], idf_by_term)
    candidates["difficulty"] = pd.qcut(
        candidates["complexity"].rank(method="first"), 3, labels=["easy", "medium", "hard"]
    ).astype(str)

    bank = candidates.sort_values(
        ["difficulty", "centrality"], ascending=[True, False]
    ).reset_index(drop=True)
    bank = bank[
        [
            "cluster",
            "doc_id",
            "section",
            "chunk_id",
            "text",
            "word_count",
            "centrality",
            "complexity",
            "difficulty",
        ]
    ]
    bank.to_csv(QUESTION_BANK_PATH, index=False)

    print(f"\nQuestion bank: {len(bank)} candidates")
    for level in ["hard", "medium", "easy"]:
        tier = bank[bank["difficulty"] == level]
        print(f"\n{level.upper()} ({len(tier)})")
        for row in tier.itertuples(index=False):
            print(f"  [cluster {row.cluster} | {row.doc_id} | {row.section}] {row.text}")

    print(f"\nsaved: {QUESTION_BANK_PATH}")
    print(f"saved: {CLUSTER_SUMMARY_PATH}")
    print(f"saved: {METRICS_PATH}")


if __name__ == "__main__":
    main()
