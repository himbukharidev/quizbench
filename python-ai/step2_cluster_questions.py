"""Step 2: TF-IDF + K-Means over chunks, then select and tier quiz questions.

Question selection:
  - chunks are clustered with K-Means (K chosen by silhouette score)
  - the chunks closest to a cluster centroid are the most representative/important
  - the selected chunks are tiered into easy / medium / hard by complexity:
    sentence length + mean IDF of the words in the sentence
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

WORD_RE = re.compile(r"[a-zA-Z][a-zA-Z\-]+")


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
