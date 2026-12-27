"""Turn submitted quiz answers into the 7 model features.

The formulas match step4_simulate_attempts.py exactly, so real attempts are
scored on the same scale the neural network was trained on.
"""
from __future__ import annotations

from typing import Any

DIFFICULTY_WEIGHTS = {"easy": 1, "medium": 2, "hard": 3}


def grade_answers(
    answers: list[dict[str, Any]],
) -> tuple[dict[str, float | int], list[dict[str, Any]], int, int]:
    tier_total = {tier: 0 for tier in DIFFICULTY_WEIGHTS}
    tier_correct = {tier: 0 for tier in DIFFICULTY_WEIGHTS}
    times: list[float] = []
    results: list[dict[str, Any]] = []

    for answer in answers:
        tier = answer["difficulty"]
        selected = answer["selected_index"]
        correct = selected is not None and selected == answer["correct_index"]
        tier_total[tier] += 1
        if correct:
            tier_correct[tier] += 1
        times.append(float(answer["time_sec"]))
        results.append(
            {
                "question_id": answer["question_id"],
                "correct": correct,
                "correct_index": answer["correct_index"],
                "selected_index": selected,
            }
        )

    total = len(answers)
    correct_count = sum(tier_correct.values())
    wrong_count = total - correct_count
    tier_accuracy = {
        tier: (
            round(tier_correct[tier] / tier_total[tier], 3)
            if tier_total[tier]
            else 0.0
        )
        for tier in DIFFICULTY_WEIGHTS
    }
    weighted_total = sum(
        tier_total[tier] * weight for tier, weight in DIFFICULTY_WEIGHTS.items()
    )
    weighted_correct = sum(
        tier_correct[tier] * weight for tier, weight in DIFFICULTY_WEIGHTS.items()
    )

    features: dict[str, float | int] = {
        "score_pct": round(100.0 * correct_count / total, 1),
        "weighted_score": round(weighted_correct / weighted_total, 4),
        "easy_accuracy": tier_accuracy["easy"],
        "medium_accuracy": tier_accuracy["medium"],
        "hard_accuracy": tier_accuracy["hard"],
        "missed_easy": tier_total["easy"] - tier_correct["easy"],
        "avg_time_sec": max(0.01, round(sum(times) / total, 2)),
    }
    return features, results, correct_count, wrong_count
