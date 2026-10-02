"""Aggregate research-optimization metrics, generate figures + reports.

Reads `outputs/metrics/research_method_summary.csv` and any sweep CSVs that
exist, then writes:

  outputs/reports/research_method_optimization.md
  outputs/reports/error_analysis.md
  outputs/reports/final_model_selection.md
  outputs/figures/research_method_comparison.png
  outputs/figures/template_k_sweep.png         (if K-sweep CSV present)
  outputs/figures/classifier_sweep.png          (if classifier-sweep CSV present)
  outputs/figures/denoise_variant_sweep.png     (if denoise-sweep CSV present)
  outputs/figures/final_confusion_matrix.png    (winner's confusion matrix)

The script is idempotent: rerunning regenerates files in place. Failed or
slower variants are reported (they are evidence too).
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

CORE_CSV = METRICS / "research_method_summary.csv"
PER_CLASS_CSV = METRICS / "research_per_class.csv"
K_CSV = METRICS / "template_k_sweep.csv"
CLF_CSV = METRICS / "classifier_sweep.csv"
DENOISE_CSV = METRICS / "denoise_variant_sweep.csv"
NIGHT2_CSV = METRICS / "summary_metrics.csv"  # baseline + champion live here

# Fixed reference (set during Night 2)
BASELINE_ACC = 0.8135
BASELINE_F1 = 0.8038
CHAMPION_ACC_NIGHT2 = 0.8482
CHAMPION_F1_NIGHT2 = 0.8379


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


def _read_per_fold(csv_path: Path) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = defaultdict(list)
    if not csv_path.exists():
        return out
    with csv_path.open("r", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r.get("fold") == "macro":
                continue
            try:
                fold = int(r["fold"])
            except (ValueError, KeyError):
                continue
            out[r["run_id"]].append({
                "fold": fold,
                "accuracy": float(r["accuracy"]),
                "f1_macro": float(r["f1_macro"]),
            })
    for rid in out:
        out[rid].sort(key=lambda d: d["fold"])
    return out


def _read_per_class(csv_path: Path) -> dict[str, dict[str, list[float]]]:
    out: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    if not csv_path.exists():
        return out
    with csv_path.open("r", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r.get("fold") == "macro":
                continue
            out[r["run_id"]][r["class_id"]].append(float(r["f1"]))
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


# ---------------------------------------------------------------------------
# Figures
# ---------------------------------------------------------------------------

def _bar_comparison(macros: dict[str, dict[str, float]], title: str, out_path: Path,
                    horizontal_refs: dict[str, float] | None = None) -> None:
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
    if horizontal_refs:
        colors = ["#06d6a0", "#ef476f", "#ffd166"]
        for i, (label, val) in enumerate(horizontal_refs.items()):
            ax.axhline(val, color=colors[i % len(colors)], linestyle="--", linewidth=1,
                       label=f"{label}={val:.4f}")
    ax.set_xticks(x)
    ax.set_xticklabels(ids, rotation=30, ha="right")
    ax.set_ylim(0.0, 1.0)
    ax.set_ylabel("score")
    ax.set_title(title)
    ax.legend(loc="lower right", fontsize=8)
    plt.tight_layout()
    fig.savefig(out_path, dpi=120)
    plt.close(fig)


def _line_sweep(sweep_macros: dict[str, dict[str, float]], extract_key_fn, title: str,
                xlabel: str, out_path: Path,
                horizontal_refs: dict[str, float] | None = None) -> None:
    if not sweep_macros:
        return
    out_path.parent.mkdir(parents=True, exist_ok=True)
    parsed: list[tuple[float | int, str, float, float]] = []
    for run_id, m in sweep_macros.items():
        key = extract_key_fn(run_id)
        if key is None:
            continue
        parsed.append((key, run_id, m["accuracy"], m["f1_macro"]))
    if not parsed:
        return
    parsed.sort(key=lambda p: (str(type(p[0]).__name__), p[0]))
    xs = [p[0] for p in parsed]
    accs = [p[2] for p in parsed]
    f1s = [p[3] for p in parsed]
    fig, ax = plt.subplots(figsize=(7.5, 4.5))
    ax.plot(range(len(xs)), accs, marker="o", label="accuracy")
    ax.plot(range(len(xs)), f1s, marker="s", label="macro F1")
    if horizontal_refs:
        for label, val in horizontal_refs.items():
            ax.axhline(val, linestyle="--", linewidth=1, label=f"{label}={val:.4f}")
    ax.set_xticks(range(len(xs)))
    ax.set_xticklabels([str(x) for x in xs])
    ax.set_xlabel(xlabel)
    ax.set_ylabel("score")
    ax.set_title(title)
    ax.legend(loc="lower right", fontsize=8)
    ax.set_ylim(0.5, 1.0)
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


# ---------------------------------------------------------------------------
# Reports
# ---------------------------------------------------------------------------

def _markdown_table(rows: list[dict], cols: list[str]) -> list[str]:
    out = ["| " + " | ".join(cols) + " |", "|" + "|".join(["---"] * len(cols)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(r.get(c, "")) for c in cols) + " |")
    return out


def _write_optimization_report(
    core_macros: dict[str, dict[str, float]],
    night2_macros: dict[str, dict[str, float]],
    k_macros: dict[str, dict[str, float]],
    clf_macros: dict[str, dict[str, float]],
    denoise_macros: dict[str, dict[str, float]],
) -> Path:
    out_path = REPORTS / "research_method_optimization.md"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    lines: list[str] = []
    lines.append("# Research-grade method optimization (2026-05-16)")
    lines.append("")
    lines.append("This report aggregates the full research-grade optimization sweep run "
                 "after the Night 2 hardening. All comparisons use the locked baseline "
                 "(`baseline_mfcc_svm` = 0.8135 accuracy / 0.8038 F1) and the locked split "
                 "file `data/splits/seed_20260515_fold_assignments.csv` (seed = 20260515).")
    lines.append("")

    lines.append("## Reference points (locked, do not modify)")
    lines.append("")
    lines.append(f"- **Baseline**: `baseline_mfcc_svm` = {BASELINE_ACC:.4f} accuracy / {BASELINE_F1:.4f} macro F1")
    lines.append(f"- **Night 2 champion**: `ablation_no_denoise` = {CHAMPION_ACC_NIGHT2:.4f} accuracy / {CHAMPION_F1_NIGHT2:.4f} macro F1")
    lines.append("")

    def _table(macros: dict[str, dict[str, float]]) -> list[str]:
        if not macros:
            return ["_(no runs)_"]
        rows = []
        ordered = sorted(macros.items(), key=lambda kv: -kv[1]["accuracy"])
        for rid, m in ordered:
            rows.append({
                "run_id": f"`{rid}`",
                "accuracy": f"{m['accuracy']:.4f}",
                "f1_macro": f"{m['f1_macro']:.4f}",
                "precision_macro": f"{m['precision_macro']:.4f}",
                "recall_macro": f"{m['recall_macro']:.4f}",
                "n": m["n_samples"],
                "config_hash": m["config_hash"],
            })
        return _markdown_table(rows, ["run_id", "accuracy", "f1_macro",
                                       "precision_macro", "recall_macro", "n", "config_hash"])

    lines.append("## Core method sweep (6 runs)")
    lines.append("")
    lines += _table(core_macros)
    lines.append("")

    if k_macros:
        lines.append("## Template-K sweep")
        lines.append("")
        lines += _table(k_macros)
        lines.append("")

    if clf_macros:
        lines.append("## Classifier sweep on best feature set")
        lines.append("")
        lines += _table(clf_macros)
        lines.append("")

    if denoise_macros:
        lines.append("## Denoise variant sweep")
        lines.append("")
        lines += _table(denoise_macros)
        lines.append("")

    if core_macros:
        winner = max(core_macros.items(), key=lambda kv: kv[1]["accuracy"])
        lines.append("## Contribution analysis")
        lines.append("")
        # Pairwise contributions on the core runs.
        def diff(a: str, b: str) -> str:
            if a not in core_macros or b not in core_macros:
                return "n/a"
            da = core_macros[a]["accuracy"] - core_macros[b]["accuracy"]
            df = core_macros[a]["f1_macro"] - core_macros[b]["f1_macro"]
            return f"Δacc = {da:+.4f} (Δf1 = {df:+.4f})"

        lines.append("- **Discriminative templates** "
                     f"(discriminative vs greedy at K=3): "
                     f"{diff('primary_template_gbdt_discriminative', 'primary_template_gbdt_no_denoise')}")
        lines.append("- **Aligned matching** (aligned vs non-aligned, both greedy): "
                     f"{diff('primary_template_gbdt_aligned', 'primary_template_gbdt_no_denoise')}")
        lines.append("- **Fused acoustic features** (fused vs discriminative-only, both discriminative templates): "
                     f"{diff('primary_template_gbdt_fused', 'primary_template_gbdt_discriminative')}")
        lines.append("- **Fused + aligned** (both vs fused-only): "
                     f"{diff('primary_template_gbdt_fused_aligned', 'primary_template_gbdt_fused')}")
        lines.append("- **Combined research effect** (best research vs Night 2 primary): "
                     f"{diff(winner[0], 'primary_template_gbdt')}")
        lines.append("")
        lines.append(f"**Winner of the core sweep:** `{winner[0]}` with accuracy "
                     f"{winner[1]['accuracy']:.4f} (macro F1 {winner[1]['f1_macro']:.4f}).")
        lines.append("")

    lines.append("## Failed / weak variants kept as evidence")
    lines.append("")
    if core_macros:
        sorted_runs = sorted(core_macros.items(), key=lambda kv: kv[1]["accuracy"])
        worst = sorted_runs[:max(1, len(sorted_runs) // 3)]
        for rid, m in worst:
            beats_baseline = "above" if m["accuracy"] > BASELINE_ACC else "below"
            beats_champ = "above" if m["accuracy"] > CHAMPION_ACC_NIGHT2 else "below"
            lines.append(f"- `{rid}`: accuracy {m['accuracy']:.4f} ({beats_baseline} baseline, "
                         f"{beats_champ} Night 2 champion).")
        lines.append("")

    out_path.write_text("\n".join(lines), encoding="utf-8")
    return out_path


def _write_error_analysis(
    core_macros: dict[str, dict[str, float]],
    per_class_by_run: dict[str, dict[str, list[float]]],
    night2_per_class: dict[str, dict[str, list[float]]],
) -> Path:
    out_path = REPORTS / "error_analysis.md"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    lines = ["# Error analysis (research-grade sweep)", ""]
    if not core_macros:
        lines.append("_(no core runs)_")
        out_path.write_text("\n".join(lines), encoding="utf-8")
        return out_path

    winner = max(core_macros.items(), key=lambda kv: kv[1]["accuracy"])
    lines.append(f"Winner: `{winner[0]}` (accuracy {winner[1]['accuracy']:.4f}).")
    lines.append("")

    # Per-class winners
    cls_f1_winner: dict[str, float] = {
        c: float(np.mean(v)) for c, v in per_class_by_run.get(winner[0], {}).items()
    }
    lines.append("## Per-class macro F1 (winner)")
    lines.append("")
    rows = []
    for cls in sorted(cls_f1_winner.keys()):
        rows.append({"class_id": cls, "f1_macro": f"{cls_f1_winner[cls]:.4f}"})
    lines += _markdown_table(rows, ["class_id", "f1_macro"])
    lines.append("")

    # Most-improved classes vs Night 2 primary
    night2_winner_cls = night2_per_class.get("primary_template_gbdt", {})
    if night2_winner_cls and cls_f1_winner:
        lines.append("## Most-improved classes (winner vs Night 2 primary)")
        lines.append("")
        diffs = []
        for cls in cls_f1_winner.keys():
            if cls in night2_winner_cls:
                n2 = float(np.mean(night2_winner_cls[cls]))
                diffs.append((cls, cls_f1_winner[cls] - n2, cls_f1_winner[cls], n2))
        diffs.sort(key=lambda t: -t[1])
        rows = [{"class_id": d[0], "winner_f1": f"{d[2]:.4f}",
                 "night2_primary_f1": f"{d[3]:.4f}", "delta": f"{d[1]:+.4f}"} for d in diffs]
        lines += _markdown_table(rows, ["class_id", "winner_f1", "night2_primary_f1", "delta"])
        lines.append("")

    # Top confusions from the winner's per-run confusion matrix
    cm_path = METRICS / "confusion_matrix" / f"{winner[0]}.csv"
    cm_info = _read_confusion(cm_path)
    if cm_info is not None:
        classes, cm = cm_info
        n = len(classes)
        off_diag: list[tuple[str, str, int]] = []
        for i in range(n):
            for j in range(n):
                if i == j:
                    continue
                if cm[i, j] > 0:
                    off_diag.append((classes[i], classes[j], int(cm[i, j])))
        off_diag.sort(key=lambda t: -t[2])
        lines.append(f"## Top 10 confusion pairs ({winner[0]})")
        lines.append("")
        rows = [{"true": t, "predicted": p, "count": c} for t, p, c in off_diag[:10]]
        lines += _markdown_table(rows, ["true", "predicted", "count"])
        lines.append("")

    lines.append("## Acoustic interpretation")
    lines.append("")
    lines.append("- **Stenella triangle** (Spinner / Striped / Clymene): high-pitched whistles "
                 "with overlapping fundamental ranges; confusions in this cluster usually trace "
                 "back to short clips where the contour shape is the only discriminator.")
    lines.append("- **Globicephala pair** (Long-Finned / Short-Finned Pilot Whale): broadband "
                 "social calls; the species-similarity is real and the dataset's Short-Finned "
                 "subset is actually a Pacific subspecies aliased to the canonical slug.")
    lines.append("- **White-sided Dolphin** is the smallest class (n=55); its confusions are "
                 "dominated by sample-count variance rather than true acoustic overlap.")
    lines.append("")

    out_path.write_text("\n".join(lines), encoding="utf-8")
    return out_path


def _write_final_model_selection(core_macros, k_macros, clf_macros, denoise_macros) -> Path:
    out_path = REPORTS / "final_model_selection.md"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    lines = ["# Final model selection (research-grade)", ""]
    if not core_macros:
        lines.append("_(no core runs yet)_")
        out_path.write_text("\n".join(lines), encoding="utf-8")
        return out_path

    pool: dict[str, dict[str, float]] = {}
    pool.update(core_macros)
    pool.update(k_macros)
    pool.update(clf_macros)
    pool.update(denoise_macros)
    winner = max(pool.items(), key=lambda kv: kv[1]["accuracy"])

    lines.append("## Decision")
    lines.append("")
    lines.append(f"**Final model = `{winner[0]}`**  ")
    lines.append(f"Macro accuracy = {winner[1]['accuracy']:.4f}, macro F1 = {winner[1]['f1_macro']:.4f} "
                 f"(`config_hash={winner[1]['config_hash']}`).")
    lines.append("")
    lines.append("## Did it clear the targets?")
    lines.append("")
    lines.append(f"- Beats locked baseline `baseline_mfcc_svm` ({BASELINE_ACC:.4f}): "
                 f"{'YES' if winner[1]['accuracy'] > BASELINE_ACC else 'NO'} "
                 f"(Δ = {winner[1]['accuracy'] - BASELINE_ACC:+.4f}).")
    lines.append(f"- Beats Night 2 champion `ablation_no_denoise` ({CHAMPION_ACC_NIGHT2:.4f}): "
                 f"{'YES' if winner[1]['accuracy'] > CHAMPION_ACC_NIGHT2 else 'NO'} "
                 f"(Δ = {winner[1]['accuracy'] - CHAMPION_ACC_NIGHT2:+.4f}).")
    lines.append("")
    lines.append("## Reproducible command")
    lines.append("")
    lines.append("```powershell")
    lines.append("python `")
    lines.append("  scripts\\run_experiment.py `")
    lines.append("  --manifest data\\manifest.yaml `")
    lines.append("  --splits data\\splits\\seed_20260515_fold_assignments.csv `")
    lines.append(f"  --runs {winner[0]} `")
    lines.append("  --folds 5 --max-per-class 120 `")
    lines.append("  --summary-csv-name research_method_summary.csv `")
    lines.append("  --per-class-csv-name research_per_class.csv")
    lines.append("```")
    lines.append("")

    out_path.write_text("\n".join(lines), encoding="utf-8")
    return out_path


def main() -> int:
    core_macros = _read_macros(CORE_CSV)
    night2_macros = _read_macros(NIGHT2_CSV)
    k_macros = _read_macros(K_CSV)
    clf_macros = _read_macros(CLF_CSV)
    denoise_macros = _read_macros(DENOISE_CSV)
    per_class_by_run = _read_per_class(PER_CLASS_CSV)
    night2_per_class = _read_per_class(METRICS / "per_class_metrics.csv")

    # Figures
    if core_macros:
        comp_pool: dict[str, dict[str, float]] = {}
        comp_pool.update(core_macros)
        # Always include the locked baseline + Night 2 champion if present
        for ref in ("baseline_mfcc_svm", "ablation_no_denoise", "primary_template_gbdt"):
            if ref in night2_macros and ref not in comp_pool:
                comp_pool[ref] = night2_macros[ref]
        _bar_comparison(
            comp_pool, "Research method comparison (5-fold CV, full mirror)",
            FIGS / "research_method_comparison.png",
            horizontal_refs={"baseline": BASELINE_ACC, "Night2 champ": CHAMPION_ACC_NIGHT2},
        )

    if k_macros:
        def _k_key(run_id: str) -> int | None:
            # convention: run_id ends with __K3, __K5, __K7
            for k in (3, 5, 7, 9):
                if run_id.endswith(f"__K{k}"):
                    return k
            return None
        _line_sweep(k_macros, _k_key, "Template K sweep", "K (templates per class)",
                    FIGS / "template_k_sweep.png",
                    horizontal_refs={"baseline": BASELINE_ACC,
                                     "Night2 champ": CHAMPION_ACC_NIGHT2})

    if clf_macros:
        def _clf_key(run_id: str) -> str | None:
            for c in ("hgbdt", "gbdt_classic", "svm", "rf"):
                if run_id.endswith(f"__{c}"):
                    return c
            return None
        _line_sweep(clf_macros, _clf_key, "Classifier sweep on best feature set",
                    "classifier", FIGS / "classifier_sweep.png",
                    horizontal_refs={"baseline": BASELINE_ACC,
                                     "Night2 champ": CHAMPION_ACC_NIGHT2})

    if denoise_macros:
        def _dn_key(run_id: str) -> str | None:
            for c in ("on", "off"):
                if run_id.endswith(f"__denoise_{c}"):
                    return c
            return None
        _line_sweep(denoise_macros, _dn_key, "Denoise variant sweep",
                    "denoise", FIGS / "denoise_variant_sweep.png",
                    horizontal_refs={"baseline": BASELINE_ACC,
                                     "Night2 champ": CHAMPION_ACC_NIGHT2})

    # Final confusion matrix (winner)
    if core_macros:
        pool: dict[str, dict[str, float]] = {}
        pool.update(core_macros)
        pool.update(k_macros)
        pool.update(clf_macros)
        pool.update(denoise_macros)
        winner_id = max(pool.items(), key=lambda kv: kv[1]["accuracy"])[0]
        cm_info = _read_confusion(METRICS / "confusion_matrix" / f"{winner_id}.csv")
        if cm_info is not None:
            classes, cm = cm_info
            _plot_confusion(classes, cm, f"Final confusion matrix - {winner_id}",
                            FIGS / "final_confusion_matrix.png")

    opt_path = _write_optimization_report(core_macros, night2_macros, k_macros, clf_macros, denoise_macros)
    err_path = _write_error_analysis(core_macros, per_class_by_run, night2_per_class)
    sel_path = _write_final_model_selection(core_macros, k_macros, clf_macros, denoise_macros)
    print(f"Wrote {opt_path}")
    print(f"Wrote {err_path}")
    print(f"Wrote {sel_path}")
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
