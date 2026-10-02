"""CSV + figure output for metrics and figures."""
from __future__ import annotations

import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


SUMMARY_FIELDS = [
    "run_id", "fold", "accuracy", "precision_macro", "recall_macro", "f1_macro",
    "n_samples", "seed", "config_hash", "created_at",
]
PER_CLASS_FIELDS = ["run_id", "fold", "class_id", "precision", "recall", "f1", "support"]


def _append_csv(rows: list[dict], path: Path, fields: list[str]) -> None:
    if not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    exists = path.exists()
    mode = "a" if exists else "w"
    with path.open(mode, encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        if not exists:
            w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in fields})


def write_summary_csv(rows: list[dict], path: Path) -> None:
    _append_csv(rows, path, SUMMARY_FIELDS)


def write_per_class_csv(rows: list[dict], path: Path) -> None:
    _append_csv(rows, path, PER_CLASS_FIELDS)


def write_confusion_matrix_csv(cm: np.ndarray, classes: list[str], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["true \\ pred"] + classes)
        for i, cid in enumerate(classes):
            w.writerow([cid] + [int(x) for x in cm[i]])


def plot_confusion_matrix(cm: np.ndarray, classes: list[str], title: str, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    n = len(classes)
    fig, ax = plt.subplots(figsize=(max(6.0, 0.6 * n + 4), max(5.0, 0.6 * n + 3)))
    row_sums = np.maximum(cm.sum(axis=1, keepdims=True), 1).astype(float)
    cm_norm = cm.astype(float) / row_sums
    im = ax.imshow(cm_norm, cmap="Blues", vmin=0, vmax=1)
    ax.set_xticks(range(n))
    ax.set_yticks(range(n))
    ax.set_xticklabels(classes, rotation=45, ha="right")
    ax.set_yticklabels(classes)
    ax.set_xlabel("predicted")
    ax.set_ylabel("true")
    ax.set_title(title)
    for i in range(n):
        for j in range(n):
            ax.text(j, i, f"{int(cm[i, j])}", ha="center", va="center",
                    color="black" if cm_norm[i, j] < 0.5 else "white", fontsize=8)
    plt.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    plt.tight_layout()
    fig.savefig(path, dpi=120)
    plt.close(fig)


def plot_per_class_f1(per_class_macro: dict[str, dict[str, float]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not per_class_macro:
        return
    classes = sorted({c for d in per_class_macro.values() for c in d.keys()})
    runs = list(per_class_macro.keys())
    width = max(0.15, 0.8 / max(len(runs), 1))
    x = np.arange(len(classes))
    fig, ax = plt.subplots(figsize=(max(6.0, 0.7 * len(classes) + 3), 4.5))
    for i, rid in enumerate(runs):
        vals = [per_class_macro[rid].get(c, 0.0) for c in classes]
        ax.bar(x + i * width, vals, width, label=rid)
    ax.set_xticks(x + width * (len(runs) - 1) / 2)
    ax.set_xticklabels(classes, rotation=45, ha="right")
    ax.set_ylabel("macro F1 across folds")
    ax.set_ylim(0.0, 1.0)
    ax.legend(loc="best", fontsize=8)
    ax.set_title("Per-class F1 by run")
    plt.tight_layout()
    fig.savefig(path, dpi=120)
    plt.close(fig)


def plot_template_match_panel(
    spec: np.ndarray,
    template: np.ndarray,
    *,
    true_class: str,
    pred_class: str,
    similarity: float,
    margin: float,
    run_id: str,
    fold: int,
    recording_id: str,
    out_path: Path,
) -> None:
    """One F8 panel: sample spectrogram | best-matching template + metadata.

    The header records true vs predicted class and the similarity / top1-top2
    margin so the figure is self-explanatory when shown on its own.
    """
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(1, 2, figsize=(9.5, 4.2))
    spec_show = spec if spec.size else np.zeros((1, 1))
    tmpl_show = template if template.size else np.zeros((1, 1))
    axes[0].imshow(spec_show, aspect="auto", origin="lower", cmap="magma")
    axes[0].set_title(f"sample spectrogram\n{recording_id}", fontsize=10)
    axes[0].set_xlabel("time bin")
    axes[0].set_ylabel("freq bin")
    axes[1].imshow(tmpl_show, aspect="auto", origin="lower", cmap="magma")
    axes[1].set_title(f"best template ({pred_class})", fontsize=10)
    axes[1].set_xlabel("time bin")
    axes[1].set_ylabel("freq bin")

    correct = true_class == pred_class
    header = (
        f"{run_id} fold={fold}  true={true_class}  pred={pred_class}"
        f"  sim={similarity:.3f}  margin={margin:.3f}  {'CORRECT' if correct else 'WRONG'}"
    )
    fig.suptitle(header, fontsize=10)
    plt.tight_layout(rect=(0, 0, 1, 0.94))
    fig.savefig(out_path, dpi=120)
    plt.close(fig)


def write_run_summary_md(summary_rows: list[dict], runs: list[str], out_path: Path,
                         credit_line: str = "Watkins Marine Mammal Sound Database, Woods Hole Oceanographic Institution and the New Bedford Whaling Museum.",
                         extra_md: str | None = None) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    lines = ["# Run summary", ""]
    lines.append("## Macro metrics across runs (fold=macro rows)")
    lines.append("")
    lines.append("| run_id | accuracy | precision_macro | recall_macro | f1_macro | n_samples |")
    lines.append("|---|---:|---:|---:|---:|---:|")
    for r in [r for r in summary_rows if r.get("fold") == "macro"]:
        lines.append(
            f"| {r['run_id']} | {r['accuracy']:.4f} | {r['precision_macro']:.4f} | "
            f"{r['recall_macro']:.4f} | {r['f1_macro']:.4f} | {r['n_samples']} |"
        )
    lines.append("")
    lines.append("## Per-fold detail")
    lines.append("")
    lines.append("| run_id | fold | accuracy | f1_macro | n_samples |")
    lines.append("|---|---:|---:|---:|---:|")
    for r in summary_rows:
        if r.get("fold") == "macro":
            continue
        lines.append(f"| {r['run_id']} | {r['fold']} | {r['accuracy']:.4f} | {r['f1_macro']:.4f} | {r['n_samples']} |")
    lines.append("")
    lines.append("## Provenance")
    lines.append(f"- Credit: *{credit_line}*")
    lines.append("- Runs: " + ", ".join(runs))
    lines.append("")
    if extra_md:
        lines.append(extra_md.strip())
        lines.append("")
    out_path.write_text("\n".join(lines), encoding="utf-8")
