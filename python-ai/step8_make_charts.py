"""Step 8: render report charts (PNG) from the saved metrics JSON files.

Reads:
    data/classifier_metrics.json              main dataset (models, CV, ablation)

Writes into python-ai/charts/ (existing data/models are never modified):
    01_class_distribution.png
    02_model_comparison.png
    03_cross_validation.png
    04_confusion_matrices.png
    05_neural_network_per_class.png
    06_ablation.png
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
CHARTS_DIR = ROOT / "charts"
MAIN_METRICS = DATA_DIR / "classifier_metrics.json"

CLASS_ORDER = ["Fail", "Average", "Top"]
MODEL_ORDER = ["logistic_regression", "random_forest", "neural_network"]
MODEL_LABELS = {
    "logistic_regression": "Logistic Regression",
    "random_forest": "Random Forest",
    "neural_network": "Neural Network",
}
MODEL_COLORS = {
    "logistic_regression": "#7b8794",
    "random_forest": "#3b82f6",
    "neural_network": "#0f9d76",
}
CLASS_COLORS = {"Fail": "#d9534f", "Average": "#e0a526", "Top": "#2a9d6f"}
METRIC_COLORS = ["#334e68", "#5fa8d3", "#0f9d76"]
TEXT_DARK = "#1f2933"
GRID_COLOR = "#d9dee5"
DPI = 150

plt.rcParams.update(
    {
        "font.size": 10,
        "font.family": "DejaVu Sans",
        "axes.titlesize": 12,
        "axes.titleweight": "bold",
        "axes.labelsize": 10,
        "axes.edgecolor": "#9aa5b1",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.facecolor": "white",
        "figure.facecolor": "white",
        "savefig.facecolor": "white",
        "legend.frameon": False,
    }
)


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def style_axes(ax) -> None:
    ax.grid(axis="y", color=GRID_COLOR, linewidth=0.8, alpha=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)


def save(fig, name: str) -> None:
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    path = CHARTS_DIR / name
    fig.savefig(path, dpi=DPI, bbox_inches="tight", pad_inches=0.15)
    plt.close(fig)
    print(f"saved: {path}")


def draw_confusion(
    ax,
    matrix: list[list[int]],
    labels: list[str],
    title: str,
    vmax: float | None = None,
    show_ylabel: bool = True,
):
    data = np.asarray(matrix, dtype=float)
    vmax = data.max() if vmax is None else vmax
    image = ax.imshow(data, cmap="Blues", vmin=0, vmax=vmax)
    ax.set_xticks(range(len(labels)), labels)
    ax.set_yticks(range(len(labels)), labels)
    ax.set_xlabel("Predicted label")
    ax.set_ylabel("True label" if show_ylabel else "")
    ax.set_title(title, fontsize=11)
    ax.tick_params(length=0)
    for spine in ax.spines.values():
        spine.set_visible(False)

    row_totals = data.sum(axis=1, keepdims=True)
    for row in range(data.shape[0]):
        for col in range(data.shape[1]):
            value = int(data[row, col])
            total = row_totals[row, 0]
            percent = 100.0 * value / total if total else 0.0
            color = "white" if value > vmax * 0.55 else TEXT_DARK
            ax.text(
                col,
                row,
                f"{value:,}\n{percent:.1f}%",
                ha="center",
                va="center",
                fontsize=9,
                color=color,
                fontweight="bold" if value == data[row].max() else "normal",
            )
    return image


def chart_class_distribution(main: dict) -> None:
    counts = main["class_counts"]
    values = [counts[label] for label in CLASS_ORDER]
    fig, ax = plt.subplots(figsize=(6.4, 3.8))
    bars = ax.bar(
        CLASS_ORDER,
        values,
        width=0.55,
        color=[CLASS_COLORS[label] for label in CLASS_ORDER],
    )
    ax.bar_label(bars, fmt="%d", padding=4, fontsize=10, fontweight="bold", color=TEXT_DARK)
    ax.set_ylim(0, max(values) * 1.16)
    ax.set_ylabel("Number of attempts")
    total_attempts = sum(values)
    ax.set_title(f"Main dataset: class distribution ({total_attempts:,} attempts)")
    style_axes(ax)
    fig.tight_layout()
    save(fig, "01_class_distribution.png")


def chart_model_comparison(main: dict) -> None:
    results = main["results"]
    x = np.arange(len(MODEL_ORDER))
    width = 0.36
    accuracy = [results[name]["accuracy"] for name in MODEL_ORDER]
    macro_f1 = [results[name]["macro_f1"] for name in MODEL_ORDER]

    fig, ax = plt.subplots(figsize=(7.8, 4.2))
    bars_acc = ax.bar(x - width / 2, accuracy, width, label="Accuracy", color=METRIC_COLORS[0])
    bars_f1 = ax.bar(x + width / 2, macro_f1, width, label="Macro F1", color=METRIC_COLORS[1])
    ax.bar_label(bars_acc, fmt="%.4f", padding=3, fontsize=8.5, color=TEXT_DARK)
    ax.bar_label(bars_f1, fmt="%.4f", padding=3, fontsize=8.5, color=TEXT_DARK)
    ax.set_xticks(x, [MODEL_LABELS[name] for name in MODEL_ORDER])
    all_values = accuracy + macro_f1
    ax.set_ylim(min(all_values) - 0.01, max(all_values) + 0.01)
    ax.set_ylabel("Score")
    test_size = int(main["dataset"]["test_size"])
    ax.set_title(f"Model comparison on the held-out test set ({test_size:,} attempts)")
    style_axes(ax)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=2)
    fig.tight_layout()
    save(fig, "02_model_comparison.png")


def chart_cross_validation(main: dict) -> None:
    cv = main["cross_validation"]["results"]
    panels = [
        ("accuracy", "5-fold CV accuracy"),
        ("macro_f1", "5-fold CV macro F1"),
    ]
    fig, axes = plt.subplots(1, 2, figsize=(10.6, 4.2), sharey=True)
    for ax, (metric, title) in zip(axes, panels):
        means = [cv[name][f"{metric}_mean"] for name in MODEL_ORDER]
        stds = [cv[name][f"{metric}_std"] for name in MODEL_ORDER]
        bars = ax.bar(
            range(len(MODEL_ORDER)),
            means,
            yerr=stds,
            capsize=4,
            width=0.58,
            color=[MODEL_COLORS[name] for name in MODEL_ORDER],
            error_kw={"ecolor": TEXT_DARK, "elinewidth": 1.2},
        )
        labels = [f"{mean:.4f}\n± {std:.4f}" for mean, std in zip(means, stds)]
        ax.bar_label(bars, labels=labels, padding=8, fontsize=8, color=TEXT_DARK)
        ax.set_xticks(
            range(len(MODEL_ORDER)),
            [MODEL_LABELS[name] for name in MODEL_ORDER],
            fontsize=9,
        )
        ax.set_ylim(
            min(means) - max(stds),
            max(means) + max(stds),
        )
        ax.set_title(title)
        style_axes(ax)
    axes[0].set_ylabel("Score (mean ± std over 5 folds)")
    fig.suptitle(f"Cross-validation on all {main['dataset']['total_attempts']:,} attempts", fontweight="bold", y=1.02)
    fig.tight_layout()
    save(fig, "03_cross_validation.png")


def chart_confusion_matrices(main: dict) -> None:
    results = main["results"]
    matrices = [np.asarray(results[name]["confusion_matrix"]) for name in MODEL_ORDER]
    vmax = max(matrix.max() for matrix in matrices)
    fig, axes = plt.subplots(1, 3, figsize=(13.4, 4.6))
    image = None
    for index, (ax, name, matrix) in enumerate(zip(axes, MODEL_ORDER, matrices)):
        title = (
            f"{MODEL_LABELS[name]}\n"
            f"acc {results[name]['accuracy']:.4f} | "
            f"F1 {results[name]['macro_f1']:.4f}"
        )
        image = draw_confusion(
            ax,
            matrix,
            CLASS_ORDER,
            title,
            vmax=vmax,
            show_ylabel=index == 0,
        )
    fig.subplots_adjust(wspace=0.32)
    fig.colorbar(image, ax=axes.tolist(), shrink=0.82, pad=0.02, label="Test attempts")
    save(fig, "04_confusion_matrices.png")


def chart_neural_network_per_class(main: dict) -> None:
    report = main["results"]["neural_network"]["report"]
    metric_names = [("precision", "Precision"), ("recall", "Recall"), ("f1-score", "F1")]
    x = np.arange(len(CLASS_ORDER))
    width = 0.25

    fig, ax = plt.subplots(figsize=(7.6, 4.3))
    for index, (metric, label) in enumerate(metric_names):
        values = [report[class_name][metric] for class_name in CLASS_ORDER]
        bars = ax.bar(
            x + (index - 1) * width,
            values,
            width,
            label=label,
            color=METRIC_COLORS[index],
        )
        ax.bar_label(bars, fmt="%.4f", padding=2, fontsize=7, color=TEXT_DARK)
    ax.set_xticks(x, CLASS_ORDER)
    all_values = [
        value
        for metric_values in (
            [report[class_name][metric] for class_name in CLASS_ORDER]
            for metric in ["precision", "recall", "f1-score"]
        )
        for value in metric_values
    ]
    ax.set_ylim(min(all_values) - 0.05, max(all_values) + 0.05)
    ax.set_ylabel("Score")
    ax.set_title("Neural Network: per-class precision, recall and F1 (test set)")
    style_axes(ax)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=3)
    fig.tight_layout()
    save(fig, "05_neural_network_per_class.png")


def chart_ablation(main: dict) -> None:
    ablation = main["ablation"]
    order = ["all_features", "without_avg_time_sec", "score_pct_only"]
    labels = ["All 7 features", "All except\navg_time_sec", "score_pct\nonly"]
    x = np.arange(len(order))
    width = 0.36
    accuracy = [ablation[key]["accuracy"] for key in order]
    macro_f1 = [ablation[key]["macro_f1"] for key in order]

    fig, ax = plt.subplots(figsize=(7.6, 4.2))
    bars_acc = ax.bar(x - width / 2, accuracy, width, label="Accuracy", color=METRIC_COLORS[0])
    bars_f1 = ax.bar(x + width / 2, macro_f1, width, label="Macro F1", color=METRIC_COLORS[1])
    ax.bar_label(bars_acc, fmt="%.4f", padding=3, fontsize=8.5, color=TEXT_DARK)
    ax.bar_label(bars_f1, fmt="%.4f", padding=3, fontsize=8.5, color=TEXT_DARK)
    ax.set_xticks(x, labels)
    all_values = accuracy + macro_f1
    ax.set_ylim(min(all_values) - 0.01, max(all_values) + 0.01)
    ax.set_ylabel("Score")
    ax.set_title("Ablation study: Neural Network with different feature sets")
    style_axes(ax)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.14), ncol=2)
    fig.tight_layout()
    save(fig, "06_ablation.png")


def main() -> None:
    main_metrics = load_json(MAIN_METRICS)

    chart_class_distribution(main_metrics)
    chart_model_comparison(main_metrics)
    chart_cross_validation(main_metrics)
    chart_confusion_matrices(main_metrics)
    chart_neural_network_per_class(main_metrics)
    chart_ablation(main_metrics)


if __name__ == "__main__":
    main()
