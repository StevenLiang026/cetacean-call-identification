"""Aggregate the accuracy-sprint metrics, write reports + figures.

Reads `outputs/metrics/accuracy_sprint_summary.csv` and per-class data,
then writes:

  outputs/reports/accuracy_sprint_report.md
  outputs/figures/accuracy_sprint_comparison.png
  outputs/figures/accuracy_sprint_confusion_matrix.png
"""
from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


ROOT = Path(__file__).resolve().parents[1]
METRICS = ROOT / "outputs" / "metrics"
FIGS = ROOT / "outputs" / "figures"
REPORTS = ROOT / "outputs" / "reports"

SUMMARY_CSV = METRICS / "accuracy_sprint_summary.csv"
PER_CLASS_CSV = METRICS / "accuracy_sprint_per_class.csv"

# Locked reference points (frozen 2026-05-17 06:13).
LOCKED_BASELINE_ACC = 0.8135
LOCKED_BASELINE_F1 = 0.8038
LOCKED_CHAMPION_ACC = 0.8766
LOCKED_CHAMPION_F1 = 0.8624
TARGET_ACC = 0.93
TARGET_F1 = 0.90


def _read_macros(csv_path: Path) -> dict[str, dict[str, float]]:
    out: dict[str, dict[str, float]] = {}
    if not csv_path.exists():
        return out
    with csv_path.open("r", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r.get("fold") != "macro":
                continue
            out[r["run_id"]] = {
                "accuracy": float(r["accuracy"]),
                "precision_macro": float(r["precision_macro"]),
                "recall_macro": float(r["recall_macro"]),
                "f1_macro": float(r["f1_macro"]),
                "n_samples": int(r["n_samples"]),
                "config_hash": r.get("config_hash", ""),
            }
    return out


def _read_confusion(csv_path: Path) -> tuple[list[str], np.ndarray] | None:
    if not csv_path.exists():
        return None
    with csv_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.reader(f)
        header = next(reader)
        classes = header[1:]
        rows = []
        for r in reader:
            rows.append([int(x) for x in r[1:]])
    return classes, np.array(rows, dtype=int)


def _plot_comparison(macros: dict[str, dict[str, float]], out_path: Path) -> None:
    if not macros:
        return
    out_path.parent.mkdir(parents=True, exist_ok=True)
    ids = sorted(macros.keys(), key=lambda k: -macros[k]["accuracy"])
    accs = [macros[k]["accuracy"] for k in ids]
    f1s = [macros[k]["f1_macro"] for k in ids]
    x = np.arange(len(ids))
    width = 0.4
    fig, ax = plt.subplots(figsize=(max(8.0, 0.7 * len(ids) + 4), 5.0))
    ax.bar(x - width / 2, accs, width, label="accuracy", color="#3a86ff")
    ax.bar(x + width / 2, f1s, width, label="macro F1", color="#fb5607")
    ax.axhline(LOCKED_BASELINE_ACC, color="#06d6a0", linestyle="--", linewidth=1,
               label=f"baseline={LOCKED_BASELINE_ACC:.4f}")
    ax.axhline(LOCKED_CHAMPION_ACC, color="#ef476f", linestyle="--", linewidth=1,
               label=f"locked champ={LOCKED_CHAMPION_ACC:.4f}")
    ax.axhline(TARGET_ACC, color="#ffd166", linestyle="--", linewidth=1,
               label=f"target={TARGET_ACC:.4f}")
    ax.set_xticks(x)
    ax.set_xticklabels(ids, rotation=30, ha="right", fontsize=8)
    ax.set_ylim(0.5, 1.0)
    ax.set_ylabel("score")
    ax.set_title("Accuracy sprint — variant comparison (5-fold CV)")
    ax.legend(loc="lower right", fontsize=8)
    plt.tight_layout()
    fig.savefig(out_path, dpi=120)
    plt.close(fig)


def _plot_confusion(classes: list[str], cm: np.ndarray, title: str, out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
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
    fig.savefig(out_path, dpi=120)
    plt.close(fig)


def _markdown_table(rows: list[dict], cols: list[str]) -> list[str]:
    out = ["| " + " | ".join(cols) + " |", "|" + "|".join(["---"] * len(cols)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(r.get(c, "")) for c in cols) + " |")
    return out


def _write_report(macros: dict[str, dict[str, float]]) -> Path:
    out_path = REPORTS / "accuracy_sprint_report.md"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    lines.append("# Accuracy sprint report (2026-05-17)")
    lines.append("")
    lines.append(f"- Target: accuracy ≥ **{TARGET_ACC:.2f}**, macro F1 ≥ **{TARGET_F1:.2f}**.")
    lines.append(f"- Locked baseline: `baseline_mfcc_svm` = **{LOCKED_BASELINE_ACC:.4f}** "
                 f"acc / **{LOCKED_BASELINE_F1:.4f}** F1.")
    lines.append(f"- Locked champion: `primary_template_gbdt_discriminative` = "
                 f"**{LOCKED_CHAMPION_ACC:.4f}** acc / **{LOCKED_CHAMPION_F1:.4f}** F1.")
    lines.append("- Splits = `data/splits/seed_20260515_fold_assignments.csv`, "
                 "seed = 20260515. Every run reads the same split file.")
    lines.append("")

    if not macros:
        lines.append("_(no runs yet)_")
        out_path.write_text("\n".join(lines), encoding="utf-8")
        return out_path

    ordered = sorted(macros.items(), key=lambda kv: -kv[1]["accuracy"])
    winner_id, winner = ordered[0]
    hit_target = winner["accuracy"] >= TARGET_ACC and winner["f1_macro"] >= TARGET_F1

    lines.append("## Headline")
    lines.append("")
    lines.append(f"- **Best legal model: `{winner_id}`** — "
                 f"accuracy **{winner['accuracy']:.4f}**, macro F1 **{winner['f1_macro']:.4f}**, "
                 f"`config_hash={winner['config_hash']}`.")
    lines.append(f"- vs locked baseline ({LOCKED_BASELINE_ACC:.4f}): "
                 f"Δacc = **{winner['accuracy'] - LOCKED_BASELINE_ACC:+.4f}**.")
    lines.append(f"- vs locked champion ({LOCKED_CHAMPION_ACC:.4f}): "
                 f"Δacc = **{winner['accuracy'] - LOCKED_CHAMPION_ACC:+.4f}**.")
    if hit_target:
        lines.append(f"- 🎯 **Target accuracy ≥ {TARGET_ACC:.2f} cleared.**")
    else:
        gap_acc = TARGET_ACC - winner["accuracy"]
        n = winner["n_samples"]
        gap_errors = int(np.ceil(gap_acc * n))
        lines.append(f"- ❌ Target NOT cleared. Remaining gap = "
                     f"{gap_acc:+.4f} accuracy ≈ {gap_errors} additional errors to remove "
                     f"on {n} test predictions.")
    lines.append("")

    lines.append("## All sprint variants (5-fold macro)")
    lines.append("")
    rows = []
    for rid, m in ordered:
        rows.append({
            "run_id": f"`{rid}`",
            "accuracy": f"{m['accuracy']:.4f}",
            "f1_macro": f"{m['f1_macro']:.4f}",
            "precision_macro": f"{m['precision_macro']:.4f}",
            "recall_macro": f"{m['recall_macro']:.4f}",
            "n_samples": m["n_samples"],
            "config_hash": m["config_hash"],
            "Δ vs champ": f"{m['accuracy'] - LOCKED_CHAMPION_ACC:+.4f}",
        })
    lines += _markdown_table(rows, ["run_id", "accuracy", "f1_macro", "precision_macro",
                                      "recall_macro", "n_samples", "config_hash", "Δ vs champ"])
    lines.append("")

    # Contribution analysis.
    lines.append("## Contribution analysis (relative to locked champion)")
    lines.append("")
    def _diff(rid: str) -> str:
        if rid not in macros:
            return "n/a"
        da = macros[rid]["accuracy"] - LOCKED_CHAMPION_ACC
        df = macros[rid]["f1_macro"] - LOCKED_CHAMPION_F1
        return f"Δacc = {da:+.4f} (Δf1 = {df:+.4f})"

    for label, run_id in (
        ("Stronger acoustic features alone", "primary_template_gbdt_strong"),
        ("Specialists", "primary_template_gbdt_specialist"),
        ("Equal-weight ensemble", "primary_template_gbdt_ensemble_equal"),
        ("Inner-CV tuned ensemble", "primary_template_gbdt_ensemble_tuned"),
        ("Train-fold augmentation", "primary_template_gbdt_augmented"),
        ("Full stack (specialist + ensemble + augment)", "primary_template_gbdt_full_stack"),
    ):
        lines.append(f"- **{label}**: {_diff(run_id)}")
    lines.append("")

    lines.append("## Failed / weak variants (kept as evidence)")
    lines.append("")
    failed = [(rid, m) for rid, m in ordered if m["accuracy"] < LOCKED_CHAMPION_ACC]
    if not failed:
        lines.append("_(no variant fell below the locked champion)_")
    else:
        for rid, m in failed:
            lines.append(f"- `{rid}`: acc={m['accuracy']:.4f} "
                         f"(Δvs champion = {m['accuracy'] - LOCKED_CHAMPION_ACC:+.4f}).")
    lines.append("")

    out_path.write_text("\n".join(lines), encoding="utf-8")
    return out_path


def main() -> int:
    macros = _read_macros(SUMMARY_CSV)
    _plot_comparison(macros, FIGS / "accuracy_sprint_comparison.png")
    if macros:
        winner_id = max(macros.items(), key=lambda kv: kv[1]["accuracy"])[0]
        cm_info = _read_confusion(METRICS / "confusion_matrix" / f"{winner_id}.csv")
        if cm_info is not None:
            classes, cm = cm_info
            _plot_confusion(classes, cm, f"Accuracy sprint confusion matrix - {winner_id}",
                            FIGS / "accuracy_sprint_confusion_matrix.png")
    p = _write_report(macros)
    print(f"Wrote {p}")
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
