"""Step 7: optional REAL benchmark on the Open University Learning Analytics
Dataset (OULAD) - discussion evidence only, not used by the app.

Files used (data/oulad/):
    studentInfo.csv          one row per student-module registration + final_result
    studentAssessment.csv    submitted assessments with score and submission day
    assessments.csv          assessment type, due day, weight (per module)
    studentRegistration.csv  registration day relative to module start

Target built from final_result:
    Fail     Fail or Withdrawn
    Average  Pass
    Top      Distinction

Features (all observable during the module, no target columns):
    weighted_score      sum(score * weight) / sum(all weights of the module)
                        (missing/unsubmitted assessment counts as 0; 0-100 scale)
    mean_score          mean score of submitted assessments (0 if none)
    submission_rate     submitted assessments / total assessments in the module
    late_rate           share of dated submissions handed in after the due day
    avg_days_early      average (due day - submitted day); positive = early
    exam_submitted      1 if the student submitted the module exam
    prev_attempts       num_of_prev_attempts
    studied_credits     studied_credits declared at registration
    late_registration   1 if the student registered after the module start
"""
from __future__ import annotations

import json
from pathlib import Path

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
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
OULAD_DIR = DATA_DIR / "oulad"
METRICS_PATH = OULAD_DIR / "oulad_classifier_metrics.json"

RANDOM_SEED = 42
TEST_SIZE = 0.2
CV_FOLDS = 5
CLASS_ORDER = ["Fail", "Average", "Top"]
KEYS = ["code_module", "code_presentation", "id_student"]
MODULE_KEYS = ["code_module", "code_presentation"]
FEATURES = [
    "weighted_score",
    "mean_score",
    "submission_rate",
    "late_rate",
    "avg_days_early",
    "exam_submitted",
    "prev_attempts",
    "studied_credits",
    "late_registration",
]
RESULT_TO_LABEL = {
    "Fail": "Fail",
    "Withdrawn": "Fail",
    "Pass": "Average",
    "Distinction": "Top",
}


def build_dataset() -> tuple[pd.DataFrame, dict]:
    info = pd.read_csv(OULAD_DIR / "studentInfo.csv")
    registration = pd.read_csv(OULAD_DIR / "studentRegistration.csv")
    assessments = pd.read_csv(OULAD_DIR / "assessments.csv")
    student_assessments = pd.read_csv(OULAD_DIR / "studentAssessment.csv")

    info = info.merge(
        registration[KEYS + ["date_registration"]],
        on=KEYS,
        how="left",
        validate="one_to_one",
    )

    module_totals = (
        assessments.groupby(MODULE_KEYS)
        .agg(
            total_assessments=("id_assessment", "count"),
            total_weight=("weight", "sum"),
        )
        .reset_index()
    )

    submissions = student_assessments.merge(
        assessments[
            [
                "id_assessment",
                "code_module",
                "code_presentation",
                "assessment_type",
                "date",
                "weight",
            ]
        ],
        on="id_assessment",
        how="left",
        validate="many_to_one",
    )
    submissions["weighted_points"] = submissions["score"].fillna(0) * submissions["weight"]
    submissions["early_days"] = submissions["date"] - submissions["date_submitted"]
    submissions["is_late"] = (submissions["early_days"] < 0).astype(float)
    submissions.loc[submissions["early_days"].isna(), "is_late"] = np.nan
    submissions["is_exam"] = (submissions["assessment_type"] == "Exam").astype(int)

    per_student = (
        submissions.groupby(KEYS)
        .agg(
            submitted=("id_assessment", "count"),
            weighted_points=("weighted_points", "sum"),
            score_sum=("score", "sum"),
            score_count=("score", "count"),
            dated_count=("early_days", "count"),
            mean_early=("early_days", "mean"),
            late_count=("is_late", "sum"),
            exam_submitted=("is_exam", "max"),
        )
        .reset_index()
    )

    df = (
        info.merge(per_student, on=KEYS, how="left", validate="one_to_one")
        .merge(module_totals, on=MODULE_KEYS, how="left", validate="many_to_one")
    )
    fill_zero = [
        "submitted",
        "weighted_points",
        "score_sum",
        "score_count",
        "dated_count",
        "mean_early",
        "late_count",
        "exam_submitted",
    ]
    df[fill_zero] = df[fill_zero].fillna(0)

    safe_weight = df["total_weight"].replace(0, np.nan)
    df["weighted_score"] = (
        (df["weighted_points"] / safe_weight)
        .fillna(df["weighted_points"] / df["total_assessments"])
        .fillna(0.0)
    )
    df["mean_score"] = np.where(
        df["score_count"] > 0, df["score_sum"] / df["score_count"].replace(0, np.nan), 0.0
    )
    df["submission_rate"] = df["submitted"] / df["total_assessments"]
    df["late_rate"] = np.where(
        df["dated_count"] > 0, df["late_count"] / df["dated_count"].replace(0, np.nan), 0.0
    )
    df["avg_days_early"] = df["mean_early"]
    df["prev_attempts"] = df["num_of_prev_attempts"]
    df["late_registration"] = (df["date_registration"] > 0).astype(int)
    df["label"] = df["final_result"].map(RESULT_TO_LABEL)
    df = df.dropna(subset=["label"]).reset_index(drop=True)

    notes = {
        "total_students_with_submissions": int((df["submitted"] > 0).sum()),
        "students_without_submissions": int((df["submitted"] == 0).sum()),
        "rows_used": int(len(df)),
    }
    return df[KEYS + FEATURES + ["label"]], notes


def build_candidates() -> dict[str, object]:
    return {
        "logistic_regression": Pipeline(
            [
                ("scaler", StandardScaler()),
                ("model", LogisticRegression(max_iter=2000, random_state=RANDOM_SEED)),
            ]
        ),
        "random_forest": RandomForestClassifier(
            n_estimators=300, min_samples_leaf=3, random_state=RANDOM_SEED, n_jobs=-1
        ),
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
    df, notes = build_dataset()
    X = df[FEATURES]
    y = df["label"]

    print(f"OULAD rows: {len(df)} | features: {', '.join(FEATURES)}")
    print("label rule: Fail = Fail+Withdrawn | Average = Pass | Top = Distinction")
    print("class distribution:", y.value_counts().to_dict())
    print("notes:", notes)
    print(
        "mean features by class:\n"
        + df.groupby("label")[FEATURES].mean().round(2).loc[CLASS_ORDER].to_string()
    )

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=TEST_SIZE, random_state=RANDOM_SEED, stratify=y
    )
    print(f"\ntrain: {len(X_train)} | test: {len(X_test)}")

    candidates = build_candidates()

    print(f"\n{CV_FOLDS}-fold cross-validation on all rows:")
    cv_results: dict[str, dict] = {}
    for name, model in candidates.items():
        cv_results[name] = cross_validate_model(model, X, y)
        print(
            f"  {name:20s} accuracy={cv_results[name]['accuracy_mean']:.4f} "
            f"± {cv_results[name]['accuracy_std']:.4f} | "
            f"macro F1={cv_results[name]['macro_f1_mean']:.4f}"
        )

    results: dict[str, dict] = {}
    for name, model in candidates.items():
        model.fit(X_train, y_train)
        results[name] = evaluate(name, model, X_test, y_test)

    best_name = max(
        results,
        key=lambda name: (results[name]["macro_f1"], results[name]["accuracy"]),
    )

    metrics = {
        "dataset": "Open University Learning Analytics Dataset (OULAD)",
        "rows": int(len(df)),
        "label_rule": {
            "Fail": "final_result in {Fail, Withdrawn}",
            "Average": "final_result == Pass",
            "Top": "final_result == Distinction",
        },
        "features": FEATURES,
        "notes": notes,
        "train_size": int(len(X_train)),
        "test_size": int(len(X_test)),
        "class_counts": {str(k): int(v) for k, v in y.value_counts().items()},
        "cross_validation": {
            "scheme": (
                f"StratifiedKFold(n_splits={CV_FOLDS}, shuffle=True, "
                f"random_state={RANDOM_SEED})"
            ),
            "results": cv_results,
        },
        "results": results,
        "selected_model": best_name,
        "usage": "Benchmark / discussion only; not loaded by the live predictor.",
    }
    METRICS_PATH.write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    print(f"\nselected model: {best_name}")
    print(f"saved metrics: {METRICS_PATH}")


if __name__ == "__main__":
    main()
