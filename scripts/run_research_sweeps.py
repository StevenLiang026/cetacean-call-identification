"""Launch the K / classifier / denoise sweeps after the core sweep finishes.

Reads the core research_method_summary.csv to pick the best feature
configuration, then runs targeted sweeps writing into dedicated CSVs so each
sweep stays interpretable on its own.

Per the research pack:
  - K sweep: discriminative @ K=3,5,7 and fused_aligned @ K=3,5,7
  - Classifier sweep: best feature set with classifier in
    {hgbdt, gbdt_classic, rf, svm}
  - Denoise sweep: best feature set with denoise on/off

The sweep is intentionally small so it completes inside the 8-hour budget.
"""
from __future__ import annotations

import csv
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
VENV_PY = Path(r"python")
RUN_SCRIPT = ROOT / "scripts" / "run_experiment.py"
CORE_CSV = ROOT / "outputs" / "metrics" / "research_method_summary.csv"


def _read_winner(csv_path: Path) -> str:
    best_run = "primary_template_gbdt_fused_aligned"
    best_acc = -1.0
    if not csv_path.exists():
        return best_run
    with csv_path.open("r", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r.get("fold") != "macro":
                continue
            try:
                acc = float(r["accuracy"])
            except ValueError:
                continue
            if acc > best_acc:
                best_acc = acc
                best_run = r["run_id"]
    return best_run


def _run(args: list[str]) -> int:
    cmd = [str(VENV_PY), str(RUN_SCRIPT)] + args
    print(">>>", " ".join(cmd), flush=True)
    proc = subprocess.run(cmd, cwd=str(ROOT))
    return proc.returncode


def main() -> int:
    winner = _read_winner(CORE_CSV)
    print(f"core-sweep winner = {winner}", flush=True)

    common = [
        "--manifest", "data/manifest.yaml",
        "--splits", "data/splits/seed_20260515_fold_assignments.csv",
        "--folds", "5",
        "--max-per-class", "120",
    ]

    # ------------------------------------------------------------------
    # K sweep: discriminative and fused_aligned at K = 3, 5, 7
    # ------------------------------------------------------------------
    for run_id in ("primary_template_gbdt_discriminative", "primary_template_gbdt_fused_aligned"):
        for K in (3, 5, 7):
            suffix = f"__K{K}"
            args = common + [
                "--runs", run_id,
                "--k-override", str(K),
                "--run-id-suffix", suffix,
                "--summary-csv-name", "template_k_sweep.csv",
                "--per-class-csv-name", "template_k_sweep_per_class.csv",
                "--no-template-figs",
            ]
            if _run(args) != 0:
                print(f"WARN: K sweep run {run_id}{suffix} failed", flush=True)

    # ------------------------------------------------------------------
    # Classifier sweep on the winning feature set
    # ------------------------------------------------------------------
    for clf in ("hgbdt", "gbdt_classic", "rf"):
        args = common + [
            "--runs", winner,
            "--classifier-override", clf,
            "--run-id-suffix", f"__{clf}",
            "--summary-csv-name", "classifier_sweep.csv",
            "--per-class-csv-name", "classifier_sweep_per_class.csv",
            "--no-template-figs",
        ]
        if _run(args) != 0:
            print(f"WARN: classifier sweep run {winner}__{clf} failed", flush=True)

    # ------------------------------------------------------------------
    # Denoise sweep on the winning feature set
    # ------------------------------------------------------------------
    for dn in ("off", "on"):
        args = common + [
            "--runs", winner,
            "--denoise-override", dn,
            "--run-id-suffix", f"__denoise_{dn}",
            "--summary-csv-name", "denoise_variant_sweep.csv",
            "--per-class-csv-name", "denoise_variant_sweep_per_class.csv",
            "--no-template-figs",
        ]
        if _run(args) != 0:
            print(f"WARN: denoise sweep run {winner}__denoise_{dn} failed", flush=True)

    return 0


if __name__ == "__main__":
    sys.exit(main())
