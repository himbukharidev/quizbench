"""Train the O*NET 31.1 career recommendation MLP and save artifacts.

Run from python-ai/:
    py step9_train_career_model.py

Outputs:
    models/career_recommender.joblib  -> scaler + MLP, processed occupation profiles, options
    data/career_metrics.json          -> dataset summary, architecture, evaluation metrics
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import train_test_split
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from service.career import (  # noqa: E402
    CAREER_METRICS_PATH,
    CAREER_MODEL_PATH,
    TOP_K,
    generate_synthetic_profiles,
    load_onet_data,
    preprocess_onet,
)

SAMPLES_PER_OCCUPATION = 64
SYNTHETIC_SEED = 42
SPLIT_TEST_SIZE = 0.2
SPLIT_SEED = 42
HIDDEN_LAYER_SIZES = (128, 64)
MAX_ITER = 60
ALPHA = 0.02
VALIDATION_FRACTION = 0.1
N_ITER_NO_CHANGE = 5

EVALUATION_NOTE = (
    "Training profiles are engineered synthetic student profiles sampled from each "
    "occupation's O*NET 31.1 profile; they are not real students or outcomes. The "
    "stratified 80/20 split holds out independently sampled profiles for the same 910 "
    "occupations (every occupation is present in both splits, with no duplicate rows), "
    "because a closed-set classifier cannot predict occupation labels excluded from "
    "training. Metrics measure recovery of synthetic profiles and are not evidence of "
    "real-world career success or accuracy for real students."
)


def main() -> None:
    started = time.perf_counter()
    raw = load_onet_data()
    artifact = preprocess_onet(raw)
    print(
        f"Preprocessed O*NET: {len(artifact['occupation_ids'])} occupations, "
        f"{len(artifact['feature_names'])} features."
    )

    features, labels = generate_synthetic_profiles(
        artifact,
        samples_per_occupation=SAMPLES_PER_OCCUPATION,
        seed=SYNTHETIC_SEED,
    )
    train_x, test_x, train_y, test_y = train_test_split(
        features,
        labels,
        test_size=SPLIT_TEST_SIZE,
        random_state=SPLIT_SEED,
        stratify=labels,
    )
    train_keys = {row.tobytes() for row in train_x}
    duplicate_overlap = int(sum(row.tobytes() in train_keys for row in test_x))
    print(
        f"Synthetic profiles: {len(labels)} total "
        f"({len(train_y)} train / {len(test_y)} test), duplicate rows across splits: {duplicate_overlap}."
    )

    model = Pipeline(
        [
            ("scaler", StandardScaler()),
            (
                "mlp",
                MLPClassifier(
                    hidden_layer_sizes=HIDDEN_LAYER_SIZES,
                    activation="relu",
                    solver="adam",
                    random_state=42,
                    max_iter=MAX_ITER,
                    alpha=ALPHA,
                    early_stopping=True,
                    validation_fraction=VALIDATION_FRACTION,
                    n_iter_no_change=N_ITER_NO_CHANGE,
                ),
            ),
        ]
    )
    training_started = time.perf_counter()
    model.fit(train_x, train_y)
    training_seconds = time.perf_counter() - training_started

    classes = [str(label) for label in model.classes_]
    class_to_index = {label: index for index, label in enumerate(classes)}
    probabilities = model.predict_proba(test_x)
    predicted_indices = probabilities.argmax(axis=1)
    predicted_labels = [classes[index] for index in predicted_indices]
    top1_accuracy = accuracy_score(test_y, predicted_labels)
    top5_indices = np.argsort(-probabilities, axis=1, kind="stable")[:, :TOP_K]
    true_indices = np.array([class_to_index[str(label)] for label in test_y])
    top5_accuracy = float((top5_indices == true_indices[:, None]).any(axis=1).mean())
    macro_f1 = f1_score(test_y, predicted_labels, average="macro", zero_division=0)

    estimator = model.named_steps["mlp"]
    parameter_count = int(
        sum(array.size for array in estimator.coefs_)
        + sum(array.size for array in estimator.intercepts_)
    )
    metrics = {
        "model_name": "career_mlp",
        "trained_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "onet_version": "31.1",
        "dataset": artifact["source_summary"],
        "feature_groups": {
            group: len(names) for group, names in artifact["feature_groups"].items()
        },
        "synthetic_training": {
            "samples_per_occupation": SAMPLES_PER_OCCUPATION,
            "total_profiles": int(len(labels)),
            "random_seed": SYNTHETIC_SEED,
            "label_source": "O*NET-SOC occupation code",
            "description": (
                "Each synthetic profile selects weighted-random subsets of skills (5-9), "
                "abilities (5-9), interests (2-3), academic subjects (2-4) and technology "
                "areas (1-3) from one occupation's O*NET profile, plus optional software "
                "tools (skipped 20% of the time; otherwise 2-7 tools, mostly occupation tools). "
                "Weights raise O*NET profile values to power 2.5 so profiles emphasize each "
                "occupation's strongest features."
            ),
        },
        "split": {
            "test_size": SPLIT_TEST_SIZE,
            "random_state": SPLIT_SEED,
            "stratify": "occupation_code",
            "train_profiles": int(len(train_y)),
            "test_profiles": int(len(test_y)),
            "train_occupations": int(len(set(train_y))),
            "test_occupations": int(len(set(test_y))),
            "duplicate_rows_across_splits": duplicate_overlap,
        },
        "architecture": {
            "model_type": "MLPClassifier",
            "input_units": int(features.shape[1]),
            "hidden_layer_sizes": list(HIDDEN_LAYER_SIZES),
            "hidden_activation": "relu",
            "output_units": int(len(classes)),
            "output_activation": "softmax",
            "loss": "log_loss",
            "solver": "adam",
            "random_state": 42,
            "max_iter": MAX_ITER,
            "alpha": ALPHA,
            "early_stopping": True,
            "validation_fraction": VALIDATION_FRACTION,
            "n_iter_no_change": N_ITER_NO_CHANGE,
            "n_iter": int(estimator.n_iter_),
            "best_validation_score": round(float(estimator.best_validation_score_), 4),
            "parameter_count": parameter_count,
            "scaler": "StandardScaler",
        },
        "results": {
            "top1_accuracy": round(float(top1_accuracy), 4),
            "top5_accuracy": round(float(top5_accuracy), 4),
            "macro_f1": round(float(macro_f1), 4),
        },
        "training_seconds": round(training_seconds, 2),
        "evaluation_note": EVALUATION_NOTE,
    }

    bundle = {
        "model_name": "career_mlp",
        "model": model,
        "feature_names": artifact["feature_names"],
        "feature_groups": artifact["feature_groups"],
        "feature_index": artifact["feature_index"],
        "profiles": artifact["profiles"],
        "occupation_ids": artifact["occupation_ids"],
        "occupations": artifact["occupations"],
        "options": artifact["options"],
        "score_note": artifact["options"]["score_note"],
        "source_summary": artifact["source_summary"],
        "training": metrics,
    }
    CAREER_MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    CAREER_METRICS_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, CAREER_MODEL_PATH)
    CAREER_METRICS_PATH.write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    print(
        f"Trained career MLP {list(HIDDEN_LAYER_SIZES)} in {training_seconds:.1f}s "
        f"({estimator.n_iter_} iterations)."
    )
    print(
        f"Test top-1 accuracy: {metrics['results']['top1_accuracy']:.4f} | "
        f"top-5 accuracy: {metrics['results']['top5_accuracy']:.4f} | "
        f"macro F1: {metrics['results']['macro_f1']:.4f}"
    )
    print(f"Saved {CAREER_MODEL_PATH.relative_to(PROJECT_ROOT)}")
    print(f"Saved {CAREER_METRICS_PATH.relative_to(PROJECT_ROOT)}")
    print(f"Total time: {time.perf_counter() - started:.1f}s")


if __name__ == "__main__":
    main()
