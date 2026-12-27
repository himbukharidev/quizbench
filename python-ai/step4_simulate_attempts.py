"""Step 4: simulate student quiz attempts with known ability -> ground-truth labels.

Each simulated student belongs to one of three ability bands (the true class):
    Fail      ability 0.10 - 0.38
    Average   ability 0.48 - 0.68
    Top       ability 0.78 - 0.96

The attempt (what the app would observe) is generated from that ability:
    - correct/wrong per question depends on ability and question difficulty
    - answer time depends on difficulty and ability plus noise
Only the observed attempt features are saved for training; ability is never saved.
Students are sampled evenly across the three classes.
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
QUIZ_PATH = DATA_DIR / "quiz.json"
ATTEMPTS_PATH = DATA_DIR / "attempts.csv"

RANDOM_SEED = 42
N_STUDENTS = 6000
ABILITY_RANGES = {
    "Fail": (0.10, 0.38),
    "Average": (0.48, 0.68),
    "Top": (0.78, 0.96),
}
QUESTION_THRESHOLDS = {"easy": 0.30, "medium": 0.50, "hard": 0.70}
RESPONSE_SLOPE = 20.0
BASE_TIME = {"easy": 22.0, "medium": 32.0, "hard": 45.0}
TIME_ABILITY_EFFECT = 30.0
TIME_NOISE_SD = 5.0


def sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def main() -> None:
    quiz = json.loads(QUIZ_PATH.read_text(encoding="utf-8"))
    questions = quiz["questions"]
    rng = random.Random(RANDOM_SEED)

    rows = []
    for student_number in range(1, N_STUDENTS + 1):
        label = rng.choice(list(ABILITY_RANGES))
        low, high = ABILITY_RANGES[label]
        ability = rng.uniform(low, high)

        results = []
        times = []
        for question in questions:
            difficulty = question["difficulty"]
            probability = sigmoid(RESPONSE_SLOPE * (ability - QUESTION_THRESHOLDS[difficulty]))
            results.append(1 if rng.random() < probability else 0)

            mean_time = BASE_TIME[difficulty] + TIME_ABILITY_EFFECT * (0.6 - ability)
            times.append(max(8.0, rng.gauss(mean_time, TIME_NOISE_SD)))

        by_tier = {
            tier: [r for r, q in zip(results, questions) if q["difficulty"] == tier]
            for tier in ("easy", "medium", "hard")
        }
        tier_counts = {tier: len(values) for tier, values in by_tier.items()}
        tier_accuracy = {
            tier: (sum(values) / len(values) if values else 0.0)
            for tier, values in by_tier.items()
        }

        correct_count = sum(results)
        total = len(questions)
        weights = {"easy": 1, "medium": 2, "hard": 3}
        weighted_total = sum(tier_counts[tier] * weights[tier] for tier in tier_counts)
        weighted_correct = sum(sum(by_tier[tier]) * weights[tier] for tier in tier_counts)

        rows.append(
            {
                "student_id": f"S{student_number:04d}",
                "correct_count": correct_count,
                "wrong_count": total - correct_count,
                "score_pct": round(100.0 * correct_count / total, 1),
                "weighted_score": round(weighted_correct / weighted_total, 4),
                "easy_accuracy": round(tier_accuracy["easy"], 3),
                "medium_accuracy": round(tier_accuracy["medium"], 3),
                "hard_accuracy": round(tier_accuracy["hard"], 3),
                "missed_easy": tier_counts["easy"] - sum(by_tier["easy"]),
                "avg_time_sec": round(sum(times) / len(times), 2),
                "label": label,
            }
        )

    attempts = pd.DataFrame(rows)
    attempts.to_csv(ATTEMPTS_PATH, index=False)

    print(f"simulated attempts: {len(attempts)} | quiz questions: {len(questions)}")
    print("\nclass distribution:")
    print(attempts["label"].value_counts().to_string())
    print("\nmean score (%) by true class:")
    print(
        attempts.groupby("label")["score_pct"]
        .agg(["count", "mean", "min", "max"])
        .round(1)
        .to_string()
    )
    print(f"\nsaved: {ATTEMPTS_PATH}")


if __name__ == "__main__":
    main()
