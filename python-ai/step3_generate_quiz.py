"""Step 3: turn selected chunks into cloze MCQs and assemble a 10-question quiz.

Per chunk:
  - drop pronoun-dependent sentences ("It starts...", "This...")
  - blank the most topic-specific word (preferring the cluster's top terms)
  - distractors = words with similar IDF from other parts of the corpus
"""
from __future__ import annotations

import random
import re
from collections import Counter

import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer

RANDOM_SEED = 42
QUIZ_SIZE = 10
TARGET_MIX = {"hard": 3, "medium": 4, "easy": 3}
TIERS = ("hard", "medium", "easy")

WORD_RE = re.compile(r"[A-Za-z]+")
REFERENTIAL_WORDS = {
    "it", "its", "this", "that", "these", "those", "they", "them", "their",
    "he", "she", "him", "her", "we", "us", "our", "such",
}
NOT_DISTRACTORS = {
    "makes", "reduces", "called", "allows", "belong", "using", "choosing",
    "chapter", "chapters", "section", "sections", "slide", "slides", "page", "pages",
    "figure", "figures", "table", "tables", "source", "sources", "reference",
    "gives", "uses", "means", "set", "non", "randomly", "labeled", "assigned",
    "correct", "absolute", "popular", "learn", "update", "updates", "weighted",
    "weight", "large", "small", "line", "hand", "test", "most", "such",
}

try:  # optional: real POS tagging when NLTK + its tagger data are installed
    from nltk import pos_tag as _nltk_pos_tag
except Exception:
    _nltk_pos_tag = None

NOUN_SUFFIXES = (
    "tion", "sion", "ment", "ness", "ity", "ance", "ence", "ship", "hood",
    "ism", "ist", "age", "ure", "ics", "logy", "graph", "meter", "oid", "dom",
    "ing",
)
ADJECTIVE_SUFFIXES = (
    "ary", "ory", "ive", "ous", "ful", "less", "able", "ible", "al", "ic",
    "ish", "like",
)
DETERMINERS_BEFORE = {
    "the", "a", "an", "this", "that", "these", "those", "each", "every", "some",
    "any", "no", "many", "few", "several", "more", "its", "their", "our",
    "your", "his", "her", "my", "one", "two", "three", "such",
}
PREPOSITIONS_BEFORE = {
    "of", "in", "on", "at", "by", "with", "for", "from", "into", "about", "as",
    "than", "between", "through", "during", "without", "within",
}
NOT_NOUNS = {
    "reduces", "updates", "uses", "makes", "means", "learns", "allows", "gives",
    "called", "using", "choosing", "belongs", "predicts", "measures", "improves",
    "helps", "squashes", "compresses", "discovers", "flags",
    "small", "large", "binary", "continuous", "slow", "fast", "easy", "hard",
    "new", "old", "good", "bad", "high", "low", "true", "false", "first", "last",
    "same", "different", "hidden", "deep", "very", "too", "quite", "rather",
}


def is_noun_like(word: str, previous: str | None) -> bool:
    """Offline noun/technical-word heuristic used when POS tagging is unavailable."""
    if word in NOT_NOUNS:
        return False
    if len(word) > 4 and word.endswith("ly"):
        return False
    if len(word) > 4 and word.endswith("ed"):
        return False
    if previous in {"too", "very", "quite", "rather", "so", "extremely", "most"}:
        return False
    if word.endswith(ADJECTIVE_SUFFIXES):
        return False
    if word.endswith(NOUN_SUFFIXES):
        return True
    if previous in DETERMINERS_BEFORE or previous in PREPOSITIONS_BEFORE:
        return True
    return False


def noun_words(text: str) -> set[str]:
    """Lowercased noun tokens: NLTK POS tags when available, heuristic otherwise."""
    tokens = WORD_RE.findall(text)
    if _nltk_pos_tag is not None:
        try:
            return {
                word.lower()
                for word, tag in _nltk_pos_tag(tokens)
                if tag.startswith("NN")
            }
        except Exception:
            pass
    words = [word.lower() for word in tokens]
    return {
        word
        for index, word in enumerate(words)
        if is_noun_like(word, words[index - 1] if index else None)
    }


def build_idf(chunks: pd.DataFrame) -> dict[str, float]:
    vectorizer = TfidfVectorizer(stop_words="english")
    vectorizer.fit(chunks["text"])
    return {
        term: float(weight)
        for term, weight in zip(vectorizer.get_feature_names_out(), vectorizer.idf_)
    }


PAGE_METADATA_RE = re.compile(
    r"^(?:page\s*\d{1,4}(?:\s*(?:/|of)\s*\d{1,4})?|\d{1,4}\s*(?:/|of)\s*\d{1,4})$",
    re.IGNORECASE,
)


def is_self_contained(text: str) -> bool:
    words = text.split()
    cleaned = text.strip()
    if len(words) < 10:
        return False
    if PAGE_METADATA_RE.fullmatch(cleaned):
        return False
    if re.search(r"\b(?:slide|chapter|page|table|figure|appendix)\s*\d*\b", cleaned, re.IGNORECASE) and len(words) < 12:
        return False
    if re.search(r"^(?:see|refer|as shown|as described|according to)\b", cleaned, re.IGNORECASE):
        return False
    first_word = re.sub(r"[^a-z]", "", words[0].lower())
    return first_word not in REFERENTIAL_WORDS


def choose_answer(text: str, cluster_terms: set[str], idf: dict[str, float]) -> str | None:
    tokens = [w.lower() for w in WORD_RE.findall(text)]
    counts = Counter(tokens)
    candidates = [w for w in tokens if len(w) >= 4 and w in idf and counts[w] == 1]
    if not candidates:
        return None
    noun_candidates = [w for w in candidates if w in noun_words(text)]
    if noun_candidates:
        candidates = noun_candidates
    preferred = [w for w in candidates if w in cluster_terms]
    pool = preferred or candidates
    return max(pool, key=lambda w: (idf.get(w, 0.0), len(w)))


def build_question(
    record: dict,
    cluster_terms: set[str],
    idf: dict[str, float],
    domain_pool: list[str],
    vocab_pool: list[str],
    rng: random.Random,
) -> dict | None:
    text = record["text"]
    if not is_self_contained(text):
        return None

    answer = choose_answer(text, cluster_terms, idf)
    if answer is None:
        return None

    pattern = re.compile(rf"\b{re.escape(answer)}\b", re.IGNORECASE)
    if not pattern.search(text):
        return None
    blanked = pattern.sub("_____", text, count=1)

    sentence_words = {w.lower() for w in WORD_RE.findall(text)}
    prefix = answer[:4]

    def usable(word: str) -> bool:
        return (
            word not in sentence_words
            and word not in cluster_terms
            and not word.startswith(prefix)
            and not prefix.startswith(word[:4])
        )

    pool = [word for word in domain_pool if usable(word)]
    if len(pool) < 3:
        pool = [word for word in vocab_pool if usable(word)]
    if len(pool) < 3:
        return None

    answer_idf = idf[answer]
    nearest = sorted(pool, key=lambda w: (abs(idf.get(w, 0.0) - answer_idf), w))[:15]
    distractors = rng.sample(nearest, 3)

    options = [answer, *distractors]
    rng.shuffle(options)
    return {
        "cluster": int(record["cluster"]),
        "doc_id": record["doc_id"],
        "section": record["section"],
        "chunk_id": int(record["chunk_id"]),
        "difficulty": record["difficulty"],
        "centrality": round(float(record["centrality"]), 4),
        "complexity": float(record["complexity"]),
        "question": blanked,
        "source_text": text,
        "options": options,
        "answer_index": options.index(answer),
        "answer": answer,
    }


def select_quiz(questions: list[dict], target_total: int) -> list[dict]:
    by_cluster: dict[int, dict[str, dict]] = {}
    for question in questions:
        tier_map = by_cluster.setdefault(question["cluster"], {})
        current = tier_map.get(question["difficulty"])
        if current is None or question["centrality"] > current["centrality"]:
            tier_map[question["difficulty"]] = question

    clusters = sorted(by_cluster)
    target = tuple(TARGET_MIX[tier] for tier in TIERS)

    if target_total == sum(target):
        states: dict[tuple[int, int, int], list[tuple[int, str]]] = {(0, 0, 0): []}
        for cluster in clusters:
            options = [tier for tier in TIERS if tier in by_cluster[cluster]]
            next_states: dict[tuple[int, int, int], list[tuple[int, str]]] = {}
            for counts, picks in states.items():
                for tier in options:
                    index = TIERS.index(tier)
                    new_counts = list(counts)
                    new_counts[index] += 1
                    if new_counts[index] > target[index]:
                        continue
                    key = tuple(new_counts)
                    if key not in next_states:
                        next_states[key] = picks + [(cluster, tier)]
            states = next_states
        if target in states:
            chosen = [by_cluster[cluster][tier] for cluster, tier in states[target]]
            return sorted(chosen, key=lambda q: TIERS[::-1].index(q["difficulty"]))

    chosen = _fallback_select(questions, target_total)
    return sorted(chosen, key=lambda q: TIERS[::-1].index(q["difficulty"]))


def _fallback_select(questions: list[dict], target_total: int) -> list[dict]:
    """Best questions for the target mix across ALL clusters (not one per cluster)."""
    by_tier = {
        tier: sorted(
            (q for q in questions if q["difficulty"] == tier),
            key=lambda q: q["centrality"],
            reverse=True,
        )
        for tier in TIERS
    }
    chosen: list[dict] = []
    chosen_ids: set[int] = set()
    for tier in TIERS:
        for question in by_tier[tier][: TARGET_MIX[tier]]:
            chosen.append(question)
            chosen_ids.add(id(question))

    if len(chosen) > target_total:
        chosen = sorted(chosen, key=lambda q: q["centrality"], reverse=True)[
            :target_total
        ]
        chosen_ids = {id(q) for q in chosen}

    if len(chosen) < target_total:
        leftovers = sorted(
            (q for q in questions if id(q) not in chosen_ids),
            key=lambda q: q["centrality"],
            reverse=True,
        )
        for question in leftovers:
            if len(chosen) >= target_total:
                break
            chosen.append(question)
    return chosen
