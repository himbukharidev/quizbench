"""Step 5: supervised learning - predict the 3 student classes from quiz attempts.

Input : data/attempts.csv (only observable attempt features + label)
Models: Logistic Regression (baseline), Random Forest, Deep Neural Network
        (MLP with 4 hidden layers: 64 -> 32 -> 16 -> 8 -> 3 output classes,
         sigmoid hidden activations, softmax output, Adam optimizer)
Output: models/student_classifier.joblib + data/classifier_metrics.json
"""
from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
)
from sklearn.model_selection import StratifiedKFold, train_test_split
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
MODELS_DIR = ROOT / "models"
ATTEMPTS_PATH = DATA_DIR / "attempts.csv"
if not ATTEMPTS_PATH.exists():
    raise FileNotFoundError(f"Missing required dataset: {ATTEMPTS_PATH}")
METRICS_PATH = DATA_DIR / "classifier_metrics.json"
MODEL_PATH = MODELS_DIR / "student_classifier.joblib"

RANDOM_SEED = 42
TEST_SIZE = 0.2
CLASS_ORDER = ["Fail", "Average", "Top"]
NN_HIDDEN_LAYERS = (64, 32, 16, 8)
NN_CONFIG = {
    "hidden_layers": list(NN_HIDDEN_LAYERS),
    "output_units": len(CLASS_ORDER),
    "hidden_activation": "sigmoid",
    "output_activation": "softmax",
    "optimizer": "adam",
    "alpha": 0.01,
    "max_iter": 800,
}
FEATURES = [
    "score_pct",
    "weighted_score",
    "easy_accuracy",
    "medium_accuracy",
    "hard_accuracy",
    "missed_easy",
    "avg_time_sec",
]
CV_FOLDS = 5
ABLATION_FEATURE_SETS = {
    "all_features": FEATURES,
    "without_avg_time_sec": [feature for feature in FEATURES if feature != "avg_time_sec"],
    "score_pct_only": ["score_pct"],
}


def build_nn_pipeline() -> Pipeline:
    return Pipeline(
        [
            ("scaler", StandardScaler()),
            (
                "model",
                MLPClassifier(
                    hidden_layer_sizes=NN_HIDDEN_LAYERS,
                    activation="logistic",
                    solver=NN_CONFIG["optimizer"],
                    alpha=NN_CONFIG["alpha"],
                    max_iter=NN_CONFIG["max_iter"],
                    random_state=RANDOM_SEED,
                ),
            ),
        ]
    )


def build_candidates() -> dict[str, object]:
    return {
        "logistic_regression": Pipeline(
            [
                ("scaler", StandardScaler()),
                ("model", LogisticRegression(max_iter=1000, random_state=RANDOM_SEED)),
            ]
        ),
        "random_forest": RandomForestClassifier(
            n_estimators=300, min_samples_leaf=3, random_state=RANDOM_SEED, n_jobs=-1
        ),
        "neural_network": build_nn_pipeline(),
    }


def cross_validate_model(model, X: pd.DataFrame, y: pd.Series) -> dict:
    splitter = StratifiedKFold(
        n_splits=CV_FOLDS, shuffle=True, random_state=RANDOM_SEED
    )
    accuracies: list[float] = []
    f1_scores: list[float] = []
    for train_index, valid_index in splitter.split(X, y):
        fold_model = clone(model)
        fold_model.fit(X.iloc[train_index], y.iloc[train_index])
        predictions = fold_model.predict(X.iloc[valid_index])
        accuracies.append(float(accuracy_score(y.iloc[valid_index], predictions)))
        f1_scores.append(float(f1_score(y.iloc[valid_index], predictions, average="macro")))
    return {
        "accuracy_mean": round(float(np.mean(accuracies)), 4),
        "accuracy_std": round(float(np.std(accuracies)), 4),
        "macro_f1_mean": round(float(np.mean(f1_scores)), 4),
        "macro_f1_std": round(float(np.std(f1_scores)), 4),
        "fold_accuracies": [round(value, 4) for value in accuracies],
        "fold_macro_f1": [round(value, 4) for value in f1_scores],
    }


def run_ablation(
    X_train: pd.DataFrame,
    X_test: pd.DataFrame,
    y_train: pd.Series,
    y_test: pd.Series,
) -> dict[str, dict]:
    results: dict[str, dict] = {}
    for name, features in ABLATION_FEATURE_SETS.items():
        model = build_nn_pipeline()
        model.fit(X_train[features], y_train)
        predictions = model.predict(X_test[features])
        results[name] = {
            "features": features,
            "accuracy": round(float(accuracy_score(y_test, predictions)), 4),
            "macro_f1": round(float(f1_score(y_test, predictions, average="macro")), 4),
        }
    return results


def evaluate(name: str, model, X_test, y_test) -> dict:
    predictions = model.predict(X_test)
    labels = [label for label in CLASS_ORDER if label in set(y_test)]
    report = classification_report(y_test, predictions, output_dict=True, zero_division=0)
    accuracy = float(accuracy_score(y_test, predictions))
    macro_f1 = float(f1_score(y_test, predictions, average="macro"))

    print(f"\n=== {name} ===")
    print(f"accuracy : {accuracy:.3f}")
    print(f"macro F1 : {macro_f1:.3f}")
    print("confusion matrix (rows = true, cols = predicted):")
    matrix = confusion_matrix(y_test, predictions, labels=labels)
    header = "              " + "".join(f"{label:>9}" for label in labels)
    print(header)
    for label, row in zip(labels, matrix):
        print(f"{label:>10}    " + "".join(f"{value:>9}" for value in row))
    print(classification_report(y_test, predictions, zero_division=0))

    return {
        "accuracy": round(accuracy, 4),
        "macro_f1": round(macro_f1, 4),
        "labels": labels,
        "confusion_matrix": matrix.tolist(),
        "report": report,
    }


def main() -> None:
    attempts = pd.read_csv(ATTEMPTS_PATH)
    X = attempts[FEATURES]
    y = attempts["label"]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=TEST_SIZE, random_state=RANDOM_SEED, stratify=y
    )
    print(f"attempts: {len(attempts)} | train: {len(X_train)} | test: {len(X_test)}")
    print(f"features: {', '.join(FEATURES)}")
    print("class counts:", y.value_counts().to_dict())
    layer_sizes = " -> ".join(
        str(width) for width in (*NN_HIDDEN_LAYERS, len(CLASS_ORDER))
    )
    print(
        f"neural network: {len(NN_HIDDEN_LAYERS)} hidden layers "
        f"{NN_HIDDEN_LAYERS} (sigmoid) + output layer ({len(CLASS_ORDER)} classes, softmax)"
    )
    print(f"architecture  : {layer_sizes} | optimizer: {NN_CONFIG['optimizer']}")

    candidates = build_candidates()

    print(f"\n{CV_FOLDS}-fold cross-validation on all attempts:")
    cv_results: dict[str, dict] = {}
    for name, model in candidates.items():
        cv_results[name] = cross_validate_model(model, X, y)
        print(
            f"  {name:20s} accuracy={cv_results[name]['accuracy_mean']:.4f} "
            f"± {cv_results[name]['accuracy_std']:.4f} | "
            f"macro F1={cv_results[name]['macro_f1_mean']:.4f}"
        )

    results: dict[str, dict] = {}
    fitted: dict[str, object] = {}
    for name, model in candidates.items():
        model.fit(X_train, y_train)
        fitted[name] = model
        results[name] = evaluate(name, model, X_test, y_test)

    ablation = run_ablation(X_train, X_test, y_train, y_test)
    print("\nAblation (neural network, same train/test split):")
    for name, result in ablation.items():
        print(
            f"  {name:24s} accuracy={result['accuracy']:.4f} | "
            f"macro F1={result['macro_f1']:.4f}"
        )

    nn_output_activation = fitted["neural_network"].named_steps["model"].out_activation_
    results["neural_network"]["hidden_activation"] = NN_CONFIG["hidden_activation"]
    results["neural_network"]["output_activation"] = nn_output_activation
    print(f"\nneural network output activation: {nn_output_activation} (softmax over 3 classes)")

    best_name = "neural_network"
    best_model = fitted[best_name]

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {
            "features": FEATURES,
            "classes": CLASS_ORDER,
            "model": best_model,
            "model_name": best_name,
            "hidden_layers": list(NN_HIDDEN_LAYERS) if best_name == "neural_network" else None,
        },
        MODEL_PATH,
    )

    metrics = {
        "random_seed": RANDOM_SEED,
        "dataset": {
            "total_attempts": int(len(attempts)),
            "train_size": int(len(X_train)),
            "test_size": int(len(X_test)),
            "features": FEATURES,
        },
        "class_counts": {str(k): int(v) for k, v in y.value_counts().items()},
        "neural_network_architecture": NN_CONFIG,
        "cross_validation": {
            "scheme": (
                f"StratifiedKFold(n_splits={CV_FOLDS}, shuffle=True, "
                f"random_state={RANDOM_SEED})"
            ),
            "results": cv_results,
        },
        "ablation": ablation,
        "results": results,
        "selected_model": best_name,
        "saved_model": MODEL_PATH.relative_to(ROOT).as_posix(),
    }
    METRICS_PATH.write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    print(f"\nselected model: {best_name} (live app model; baselines remain in report)")
    demo = X_test.head(3)
    print("\ndemo predictions:")
    for index, row in demo.iterrows():
        prediction = best_model.predict(row.to_frame().T)[0]
        true_label = y_test.loc[index]
        print(
            f"  score={row['score_pct']}% | easy={row['easy_accuracy']} "
            f"| medium={row['medium_accuracy']} | hard={row['hard_accuracy']} "
            f"| time={row['avg_time_sec']}s -> predicted={prediction} (true={true_label})"
        )

    print(f"\nsaved model  : {MODEL_PATH}")
    print(f"saved metrics: {METRICS_PATH}")


if __name__ == "__main__":
    main()
