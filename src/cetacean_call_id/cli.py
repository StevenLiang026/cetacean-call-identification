"""CLI: scripts/run_experiment.py is a thin wrapper around cli.main()."""
from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from dataclasses import replace
from pathlib import Path

import numpy as np

from . import data as D
from . import experiments as E
from . import features as F
from . import reporting as R
from . import templates as T


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="Cetacean call ID experiments")
    p.add_argument("--manifest", required=True, type=Path)
    p.add_argument("--splits", default=None, type=Path,
                   help="Optional split CSV; falls back to manifest.recordings[].split")
    p.add_argument("--runs", nargs="+", required=True, choices=sorted(E.PRESETS.keys()))
    p.add_argument("--outputs-root", default=Path("outputs"), type=Path)
    p.add_argument("--target-sr", default=22050, type=int)
    p.add_argument("--clip-s", default=4.0, type=float)
    p.add_argument("--smoke", action="store_true",
                   help="smoke test: cap to 5 recordings per class, single fold")
    p.add_argument("--max-per-class", default=80, type=int)
    p.add_argument("--folds", default=5, type=int)
    p.add_argument("--no-template-figs", action="store_true",
                   help="skip generating outputs/figures/template_matches/*.png")
    p.add_argument("--k-override", default=None, type=int,
                   help="Override RunConfig.k_per_class for every run in --runs")
    p.add_argument("--classifier-override", default=None,
                   choices=["hgbdt", "gbdt_classic", "svm", "rf"],
                   help="Override RunConfig.classifier for every run in --runs")
    p.add_argument("--denoise-override", default=None, choices=["on", "off"],
                   help="Override RunConfig.use_denoise for every run in --runs")
    p.add_argument("--run-id-suffix", default="",
                   help="Append this suffix to every produced run_id (useful for sweeps)")
    p.add_argument("--summary-csv-name", default="summary_metrics.csv",
                   help="Override the summary CSV filename (default summary_metrics.csv)")
    p.add_argument("--per-class-csv-name", default="per_class_metrics.csv")
    return p.parse_args(argv)


def _collect_recordings(manifest: D.Manifest, splits_csv: Path | None) -> tuple[
    dict[str, list[tuple[str, str]]], dict[str, int]
]:
    local_root = Path(manifest.local_root)
    selected = {c.class_id for c in manifest.classes if c.selected}
    recordings_per_class: dict[str, list[tuple[str, str]]] = defaultdict(list)
    fold_assignments: dict[str, int] = {}

    for rec in manifest.recordings:
        if rec.class_id not in selected:
            continue
        if rec.split and rec.split.startswith("fold_"):
            try:
                fold_assignments[rec.recording_id] = int(rec.split.split("_")[1])
            except Exception:
                pass
        abs_path = (local_root / rec.relative_path).resolve()
        if not abs_path.exists():
            continue
        recordings_per_class[rec.class_id].append((rec.recording_id, str(abs_path)))

    if splits_csv is not None and splits_csv.exists():
        for r in D.load_split_csv(splits_csv):
            try:
                fold_assignments[r["recording_id"]] = int(r["fold"])
            except Exception:
                pass

    return recordings_per_class, fold_assignments


def _generate_template_match_figures(
    fold_details: list[dict],
    out_dir: Path,
    *,
    run_id: str,
    n_correct: int = 2,
    n_wrong: int = 2,
) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    candidates: list[dict] = []
    for fd in fold_details:
        fold = fd["fold"]
        templates_map = fd["templates_map"] or {}
        if not templates_map:
            continue
        for rec, true_lab, pred_lab, audio_tuple in zip(
            fd["test_records"], fd["y_test_label"], fd["y_pred_label"], fd["test_audio"]
        ):
            _cid, rid, x, sr = audio_tuple
            stft = F.stft_spectrogram(x, sr)
            best_by_cls = T.best_template_per_class(stft, templates_map)
            sims = sorted([v["similarity"] for v in best_by_cls.values()], reverse=True)
            top1 = sims[0] if sims else 0.0
            top2 = sims[1] if len(sims) > 1 else 0.0
            margin = top1 - top2
            sim_pred = float(best_by_cls.get(pred_lab, {}).get("similarity", top1))
            tmpl_pred = best_by_cls.get(pred_lab, {}).get("template")
            if tmpl_pred is None:
                tmpl_pred = next(iter(best_by_cls.values()))["template"]
            spec_show = T._resize_2d(stft, 64, 64)
            candidates.append({
                "fold": fold, "recording_id": rid,
                "true_class": true_lab, "pred_class": pred_lab,
                "correct": true_lab == pred_lab,
                "similarity": sim_pred, "margin": margin,
                "spec": spec_show, "template": tmpl_pred,
            })
    if not candidates:
        return []
    wrong = sorted([c for c in candidates if not c["correct"]], key=lambda c: c["margin"])
    correct = sorted([c for c in candidates if c["correct"]], key=lambda c: c["margin"], reverse=True)
    picks: list[dict] = []
    picks.extend(correct[:n_correct])
    picks.extend(wrong[:n_wrong])
    needed = (n_correct + n_wrong) - len(picks)
    if needed > 0:
        extras = sorted(correct, key=lambda c: c["margin"])
        for c in extras:
            if c in picks:
                continue
            picks.append(c)
            if len(picks) >= n_correct + n_wrong:
                break

    written: list[Path] = []
    for i, pick in enumerate(picks):
        tag = "correct" if pick["correct"] else "wrong"
        safe_rid = pick["recording_id"].replace("/", "_").replace("\\", "_")
        out_path = out_dir / f"{run_id}_fold{pick['fold']}_{tag}_{i:02d}_{safe_rid}.png"
        R.plot_template_match_panel(
            spec=pick["spec"], template=pick["template"],
            true_class=pick["true_class"], pred_class=pick["pred_class"],
            similarity=pick["similarity"], margin=pick["margin"],
            run_id=run_id, fold=pick["fold"], recording_id=pick["recording_id"],
            out_path=out_path,
        )
        written.append(out_path)
    return written


def _resolve_run_configs(args) -> list[tuple[str, E.RunConfig]]:
    out: list[tuple[str, E.RunConfig]] = []
    for name in args.runs:
        base = E.PRESETS[name]
        cfg = E.RunConfig(**{**base.__dict__})
        if args.k_override is not None:
            cfg.k_per_class = int(args.k_override)
        if args.classifier_override is not None:
            cfg.classifier = args.classifier_override
        if args.denoise_override is not None:
            cfg.use_denoise = (args.denoise_override == "on")
        if args.run_id_suffix:
            cfg.run_id = f"{name}{args.run_id_suffix}"
        out.append((cfg.run_id, cfg))
    return out


def main(argv=None) -> int:
    args = parse_args(argv)
    manifest = D.load_manifest(args.manifest)
    recordings_per_class, fold_assignments = _collect_recordings(manifest, args.splits)

    cap = 5 if args.smoke else args.max_per_class
    k_folds = 1 if args.smoke else args.folds
    rng = np.random.default_rng(20260515)
    for cid, items in list(recordings_per_class.items()):
        if len(items) > cap:
            idx = rng.choice(len(items), size=cap, replace=False)
            recordings_per_class[cid] = [items[i] for i in sorted(idx)]
        elif len(items) == 0:
            del recordings_per_class[cid]

    print(f"selected classes: {len(recordings_per_class)}", flush=True)
    for cid in sorted(recordings_per_class):
        print(f"  {cid}: {len(recordings_per_class[cid])}", flush=True)

    if len(recordings_per_class) < 2:
        print("ERROR: fewer than 2 classes have local recordings; cannot run.", file=sys.stderr)
        return 2

    summary_csv = args.outputs_root / "metrics" / args.summary_csv_name
    per_class_csv = args.outputs_root / "metrics" / args.per_class_csv_name
    all_summary_rows: list[dict] = []
    per_class_macro: dict[str, dict[str, float]] = {}

    cache = E.RunCache(target_sr=args.target_sr, clip_s=args.clip_s)

    for run_id, cfg in _resolve_run_configs(args):
        print(f"\n=== run: {run_id} (denoise={cfg.use_denoise}, cwt={cfg.use_cwt}, "
              f"template={cfg.use_template}, strategy={cfg.template_strategy}, "
              f"K={cfg.k_per_class}, aligned={cfg.use_aligned}, fused={cfg.use_fused}, "
              f"clf={cfg.classifier}) ===", flush=True)
        capture_details = (run_id.startswith("primary_template_gbdt")) and not args.no_template_figs
        selected_path = args.outputs_root / "reports" / f"selected_templates_{run_id}.csv"
        result = E.run_one(
            cfg, recordings_per_class, fold_assignments, k_folds,
            args.target_sr, args.clip_s,
            return_fold_details=capture_details,
            cache=cache,
            selected_templates_path=str(selected_path) if cfg.use_template else None,
        )

        R.write_summary_csv(result["summary"], summary_csv)
        R.write_per_class_csv(result["per_class"], per_class_csv)
        cm = np.array(result["confusion_matrix"])
        R.write_confusion_matrix_csv(
            cm, result["classes"], args.outputs_root / "metrics" / "confusion_matrix" / f"{run_id}.csv"
        )
        R.plot_confusion_matrix(
            cm, result["classes"], f"Confusion matrix - {run_id}",
            args.outputs_root / "figures" / "confusion_matrix" / f"{run_id}.png",
        )
        if run_id == "primary_template_gbdt":
            R.plot_confusion_matrix(
                cm, result["classes"], f"Confusion matrix - {run_id}",
                args.outputs_root / "figures" / "confusion_matrix.png",
            )
        if capture_details and result.get("fold_details"):
            written = _generate_template_match_figures(
                result["fold_details"],
                args.outputs_root / "figures" / "template_matches" / run_id,
                run_id=run_id,
            )
            print(f"template-match figures written: {len(written)}", flush=True)

        all_summary_rows.extend(result["summary"])
        f1_by_class: dict[str, list[float]] = defaultdict(list)
        for row in result["per_class"]:
            f1_by_class[row["class_id"]].append(row["f1"])
        per_class_macro[run_id] = {c: float(np.mean(v)) for c, v in f1_by_class.items()}

    R.plot_per_class_f1(per_class_macro, args.outputs_root / "figures" / "per_class_f1_bars.png")
    R.write_run_summary_md(
        all_summary_rows, [rid for rid, _ in _resolve_run_configs(args)],
        args.outputs_root / "reports" / "run_summary.md",
    )
    print(f"\nWritten: {summary_csv}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
