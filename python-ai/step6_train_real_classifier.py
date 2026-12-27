"""Step 6: train the 3-class student classifier on a REAL dataset.

Dataset: UCI Machine Learning Repository ID 320, "Student Performance"
(Cortez & Silva, 2008) - real students and real school grades.
    data/real/student-mat.csv  (395 students, mathematics)
    data/real/student-por.csv  (649 students, Portuguese language)

Target built from the final grade G3 (Portuguese 0-20 scale):
    Fail     G3 < 10      (below the passing mark, 10)
    Average  10 <= G3 < 15
    Top      G3 >= 15

Features (inputs the model is allowed to see):
    G1, G2      first and second period grades (out of 20)
    failures    number of past class failures
    absences    number of school absences
    studytime   weekly study time (1 = <2h, 2 = 2-5h, 3 = 5-10h, 4 = >10h)
G3 is never used as a feature (it defines the label).
"""
from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
REAL_DIR = DATA_DIR / "real"
MODELS_DIR = ROOT / "models"
MAT_PATH = REAL_DIR / "student-mat.csv"
POR_PATH = REAL_DIR / "student-por.csv"
LABELED_PATH = REAL_DIR / "students_labeled.csv"
METRICS_PATH = REAL_DIR / "real_classifier_metrics.json"
MODEL_PATH = MODELS_DIR / "real_student_classifier.joblib"

RANDOM_SEED = 42
TEST_SIZE = 0.2
CLASS_ORDER = ["Fail", "Average", "Top"]
FEATURES = ["G1", "G2", "failures", "absences", "studytime"]


def evaluate(name: str, model, X_test, y_test) -> dict:
    predictions = model.predict(X_test)
    labels = [label for label in CLASS_ORDER if label in set(y_test)]
    report = classification_report(y_test, predictions, output_dict=True, zero_division=0)
    accuracy = float(accuracy_score(y_test, predictions))
    macro_f1 = float(f1_score(y_test, predictions, average="macro"))

    print(f"\n=== {name} ===")
    print(f"accuracy : {accuracy:.3f}")
    print(f"macro F1 : {macro_f1:.3f}")
    matrix = confusion_matrix(y_test, predictions, labels=labels)
    print("confusion matrix (rows = true, cols = predicted):")
    print("              " + "".join(f"{label:>9}" for label in labels))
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
    math = pd.read_csv(MAT_PATH, sep=";")
    math["course"] = "math"
    portuguese = pd.read_csv(POR_PATH, sep=";")
    portuguese["course"] = "portuguese"
    df = pd.concat([math, portuguese], ignore_index=True)

    df["label"] = np.select(
        [df["G3"] < 10, df["G3"] < 15],
        ["Fail", "Average"],
        default="Top",
    )
    df.to_csv(LABELED_PATH, index=False)

    print(f"real dataset rows: {len(df)} (math={len(math)}, portuguese={len(portuguese)})")
    print("marks rule: Fail < 10 | Average 10-14 | Top >= 15 (out of 20)")
    print("\nclass distribution:")
    print(df["label"].value_counts().sort_index().to_string())
    print("\nmean grades by class (out of 20):")
    print(
        df.groupby("label")[["G1", "G2", "G3"]]
        .mean()
        .round(1)
        .loc[CLASS_ORDER]
        .to_string()
    )

    X = df[FEATURES]
    y = df["label"]
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=TEST_SIZE, random_state=RANDOM_SEED, stratify=y
    )
    print(f"\ntrain: {len(X_train)} | test: {len(X_test)} | features: {', '.join(FEATURES)}")

    candidates = {
        "logistic_regression": Pipeline(
            [
                ("scaler", StandardScaler()),
                ("model", LogisticRegression(max_iter=1000, random_state=RANDOM_SEED)),
            ]
        ),
        "random_forest": RandomForestClassifier(
            n_estimators=300, min_samples_leaf=2, random_state=RANDOM_SEED, n_jobs=-1
        ),
    }

    results: dict[str, dict] = {}
    fitted: dict[str, object] = {}
    for name, model in candidates.items():
        model.fit(X_train, y_train)
        fitted[name] = model
        results[name] = evaluate(name, model, X_test, y_test)

    best_name = max(
        results,
        key=lambda name: (results[name]["macro_f1"], results[name]["accuracy"]),
    )
    best_model = fitted[best_name]

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {"features": FEATURES, "classes": CLASS_ORDER, "model": best_model}, MODEL_PATH
    )

    metrics = {
        "dataset": "UCI Student Performance (ID 320), real students",
        "rows": int(len(df)),
        "label_rule": {"Fail": "G3 < 10", "Average": "10 <= G3 < 15", "Top": "G3 >= 15"},
        "features": FEATURES,
        "train_size": int(len(X_train)),
        "test_size": int(len(X_test)),
        "class_counts": {str(k): int(v) for k, v in y.value_counts().items()},
        "results": results,
        "selected_model": best_name,
        "saved_model": str(MODEL_PATH.relative_to(ROOT)),
    }
    METRICS_PATH.write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    print(f"\nselected model: {best_name}")
    print("\ndemo predictions on test rows:")
    print(X_test.head(3).join(y_test.rename("true_label")).to_string())
    print(f"\nsaved model  : {MODEL_PATH}")
    print(f"saved metrics: {METRICS_PATH}")


if __name__ == "__main__":
    main()
