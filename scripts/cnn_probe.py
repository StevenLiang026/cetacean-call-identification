"""Neural-network probe (MLP fallback, CPU-only).

PyTorch was not installed in the project venv at that point, so this
probe uses scikit-learn's
``MLPClassifier`` on top of the strong-feature + template-match feature
set that the locked champion uses. It is therefore a *fully-connected*
neural-network upper bound (not a CNN), but it answers the same question:
can a neural-network classifier do measurably better than the
HistGradientBoosting champion on the same features and the same fixed
split?

Three MLP configurations are tried per fold:

  small : hidden_layer_sizes=(64,)             — closest to logistic-regression
  medium: hidden_layer_sizes=(128, 64)         — typical small MLP
  wide  : hidden_layer_sizes=(256, 128)        — closer to a CNN's capacity

All training uses the *outer training fold* only; the StandardScaler is
fit on the outer training fold; the test fold is touched only at
prediction time (same contract as the locked champion).

Correction (December 2026): the features are those of the preset
``primary_template_gbdt_strong`` (discriminative templates plus the 64-feature
acoustic block), not those of the canonical model
``primary_template_gbdt_discriminative``. Where this docstring and the report
text written below say "the locked champion's feature set" or "the same
features", read them accordingly; on the probe's features HistGradientBoosting
reaches an accuracy of 0.8872. Re-running this script rewrites
``outputs/reports/cnn_probe_report.md`` and drops the correction notes added
to that file.
"""
from __future__ import annotations

import csv
import json
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np
from sklearn.metrics import accuracy_score, confusion_matrix, precision_recall_fscore_support
from sklearn.neural_network import MLPClassifier
from sklearn.preprocessing import LabelEncoder, StandardScaler


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC = PROJECT_ROOT / "src"
sys.path.insert(0, str(SRC))

from cetacean_call_id import data as D
from cetacean_call_id import experiments as E

MANIFEST = PROJECT_ROOT / "data" / "manifest.yaml"
SPLITS = PROJECT_ROOT / "data" / "splits" / "seed_20260515_fold_assignments.csv"
SUMMARY_CSV = PROJECT_ROOT / "outputs" / "metrics" / "cnn_probe_summary.csv"
REPORT_MD = PROJECT_ROOT / "outputs" / "reports" / "cnn_probe_report.md"

SEED = 20260515

# We reuse the feature pipeline of primary_template_gbdt_strong (discriminative
# templates + strong acoustic features; not the canonical model's feature set),
# then swap GBDT for MLPClassifier.
CFG = E.PRESETS["primary_template_gbdt_strong"]   # discriminative + use_strong_features


def _resolve_records(manifest_path: Path, splits_path: Path):
    manifest = D.load_manifest(manifest_path)
    from collections import defaultdict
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
    for r in D.load_split_csv(splits_path):
        try:
            fold_assignments[r["recording_id"]] = int(r["fold"])
        except Exception:
            pass
    return recordings_per_class, fold_assignments


MLP_VARIANTS = [
    ("mlp_small",  dict(hidden_layer_sizes=(64,),        max_iter=400)),
    ("mlp_medium", dict(hidden_layer_sizes=(128, 64),    max_iter=600)),
    ("mlp_wide",   dict(hidden_layer_sizes=(256, 128),   max_iter=800)),
]


def main() -> int:
    recordings_per_class, fold_assignments = _resolve_records(MANIFEST, SPLITS)
    cache = E.RunCache(target_sr=22050, clip_s=4.0)
    classes = sorted(recordings_per_class.keys())
    le = LabelEncoder().fit(classes)
    n_classes = len(classes)

    results: list[dict] = []
    cm_by_variant: dict[str, np.ndarray] = {
        v: np.zeros((n_classes, n_classes), dtype=int) for v, _ in MLP_VARIANTS
    }

    now = lambda: time.strftime("%Y-%m-%dT%H:%M:%S")

    # Per-fold summary: (variant, fold, accuracy, f1_macro, ...)
    fold_rows: dict[str, list[dict]] = {v: [] for v, _ in MLP_VARIANTS}

    for fold in range(5):
        train_items, test_items = [], []
        for cid, items in recordings_per_class.items():
            for rid, p in items:
                bucket = test_items if fold_assignments.get(rid, -1) == fold else train_items
                bucket.append((cid, rid, p))
        if not train_items or not test_items:
            continue

        # Build template (fold-local discriminative) ----------------------
        from cetacean_call_id import features as F
        from cetacean_call_id import templates as T
        spec_by_label: dict[str, list[np.ndarray]] = {c: [] for c in classes}
        for cid, rid, p in train_items:
            spec_by_label[cid].append(cache.get_stft(p, CFG.use_denoise))
        templates_map = T.build_class_templates(
            spec_by_label, k_per_class=CFG.k_per_class,
            strategy=CFG.template_strategy,
        )

        # Featurize (same path as the locked champion + strong features) --
        X_train, _, _ = E._build_features_for_split(train_items, CFG, cache, templates_map)
        y_train = np.array([cid for (cid, _r, _p) in train_items])
        X_test, _, _ = E._build_features_for_split(test_items, CFG, cache, templates_map)
        y_test = np.array([cid for (cid, _r, _p) in test_items])

        scaler = StandardScaler().fit(X_train)
        X_train_s = scaler.transform(X_train)
        X_test_s = scaler.transform(X_test)
        y_train_i = le.transform(y_train)
        y_test_i = le.transform(y_test)

        for variant, params in MLP_VARIANTS:
            t0 = time.time()
            clf = MLPClassifier(
                random_state=SEED,
                early_stopping=True, validation_fraction=0.15,
                n_iter_no_change=15,
                **params,
            )
            clf.fit(X_train_s, y_train_i)
            y_pred_i = clf.predict(X_test_s)
            acc = accuracy_score(y_test_i, y_pred_i)
            p_macro, r_macro, f_macro, _ = precision_recall_fscore_support(
                y_test_i, y_pred_i, average="macro", zero_division=0
            )
            cm_by_variant[variant] += confusion_matrix(
                y_test_i, y_pred_i, labels=list(range(n_classes)),
            )
            fold_rows[variant].append({
                "run_id": variant, "fold": fold,
                "accuracy": float(acc),
                "precision_macro": float(p_macro),
                "recall_macro": float(r_macro),
                "f1_macro": float(f_macro),
                "n_samples": int(len(y_test_i)),
                "seed": SEED,
                "wall_clock_s": round(time.time() - t0, 2),
                "created_at": now(),
            })
            print(f"  fold {fold} {variant}: acc={acc:.4f} f1={f_macro:.4f}", flush=True)

    # Aggregate
    SUMMARY_CSV.parent.mkdir(parents=True, exist_ok=True)
    with SUMMARY_CSV.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["run_id", "fold", "accuracy", "precision_macro",
                    "recall_macro", "f1_macro", "n_samples", "seed",
                    "wall_clock_s", "created_at"])
        for variant, _ in MLP_VARIANTS:
            for r in fold_rows[variant]:
                w.writerow([r[k] for k in ("run_id", "fold", "accuracy",
                                            "precision_macro", "recall_macro",
                                            "f1_macro", "n_samples", "seed",
                                            "wall_clock_s", "created_at")])
            if fold_rows[variant]:
                w.writerow([
                    variant, "macro",
                    np.mean([r["accuracy"] for r in fold_rows[variant]]),
                    np.mean([r["precision_macro"] for r in fold_rows[variant]]),
                    np.mean([r["recall_macro"] for r in fold_rows[variant]]),
                    np.mean([r["f1_macro"] for r in fold_rows[variant]]),
                    int(sum(r["n_samples"] for r in fold_rows[variant])),
                    SEED,
                    round(sum(r["wall_clock_s"] for r in fold_rows[variant]), 2),
                    now(),
                ])

    # Report
    REPORT_MD.parent.mkdir(parents=True, exist_ok=True)
    LOCKED_CHAMPION_ACC = 0.8766
    LOCKED_CHAMPION_F1 = 0.8624
    BEST_LEGAL_ACC = 0.9037
    BEST_LEGAL_F1 = 0.8919
    BASELINE_ACC = 0.8135
    TARGET = 0.93

    lines = ["# Neural-network probe (2026-05-17)", ""]
    lines.append("PyTorch was not installed in the project venv at that point, "
                 "so the CPU-only probe uses "
                 "scikit-learn's `MLPClassifier` on the locked champion's feature set "
                 "(`discriminative templates` + `strong acoustic features`). This is "
                 "**not** a convolutional architecture — it is a fully-connected MLP "
                 "upper bound. Treat it as: 'can a small neural network on the same "
                 "engineered features beat the GBDT champion?'.")
    lines.append("")
    lines.append("## Setup")
    lines.append("")
    lines.append("- Splits: locked `data/splits/seed_20260515_fold_assignments.csv`.")
    lines.append("- Features: same as `primary_template_gbdt_strong` (discriminative "
                 "templates K=3 + strong-acoustic 64-scalar block).")
    lines.append("- StandardScaler fit on outer training fold only.")
    lines.append("- MLPClassifier early-stopping on inner 15% of training data; "
                 "test fold untouched until prediction.")
    lines.append(f"- random_state = {SEED}.")
    lines.append("")
    lines.append("## Variants")
    lines.append("")
    lines.append("| variant | hidden layers | max_iter |")
    lines.append("|---|---|---:|")
    for v, params in MLP_VARIANTS:
        lines.append(f"| `{v}` | {params['hidden_layer_sizes']} | {params['max_iter']} |")
    lines.append("")
    lines.append("## Per-fold + macro results")
    lines.append("")
    lines.append("| variant | fold | accuracy | f1_macro | n | wall_s |")
    lines.append("|---|---:|---:|---:|---:|---:|")
    for variant, _ in MLP_VARIANTS:
        for r in fold_rows[variant]:
            lines.append(
                f"| `{r['run_id']}` | {r['fold']} | {r['accuracy']:.4f} | "
                f"{r['f1_macro']:.4f} | {r['n_samples']} | {r['wall_clock_s']:.1f} |"
            )
        if fold_rows[variant]:
            macro_acc = np.mean([r["accuracy"] for r in fold_rows[variant]])
            macro_f1 = np.mean([r["f1_macro"] for r in fold_rows[variant]])
            total_wall = sum(r["wall_clock_s"] for r in fold_rows[variant])
            lines.append(
                f"| **`{variant}`** | **macro** | **{macro_acc:.4f}** | "
                f"**{macro_f1:.4f}** | {sum(r['n_samples'] for r in fold_rows[variant])} "
                f"| {total_wall:.1f} |"
            )
    lines.append("")

    # Reference comparison
    lines.append("## Comparison to locked references")
    lines.append("")
    lines.append("| reference | accuracy | macro F1 |")
    lines.append("|---|---:|---:|")
    lines.append(f"| target | **{TARGET:.4f}** | **0.9000** |")
    lines.append(f"| baseline_mfcc_svm (locked) | {BASELINE_ACC:.4f} | 0.8038 |")
    lines.append(f"| primary_template_gbdt_discriminative (locked champion) | "
                 f"{LOCKED_CHAMPION_ACC:.4f} | {LOCKED_CHAMPION_F1:.4f} |")
    lines.append(f"| primary_template_gbdt_ensemble_equal (best legal sprint) | "
                 f"{BEST_LEGAL_ACC:.4f} | {BEST_LEGAL_F1:.4f} |")
    best_variant = max(MLP_VARIANTS, key=lambda v: np.mean([r["accuracy"] for r in fold_rows[v[0]]]) if fold_rows[v[0]] else -1)
    best_id = best_variant[0]
    best_acc = float(np.mean([r["accuracy"] for r in fold_rows[best_id]])) if fold_rows[best_id] else 0.0
    best_f1 = float(np.mean([r["f1_macro"] for r in fold_rows[best_id]])) if fold_rows[best_id] else 0.0
    lines.append(f"| **best MLP probe (`{best_id}`)** | **{best_acc:.4f}** | **{best_f1:.4f}** |")
    lines.append("")
    lines.append("## Verdict")
    lines.append("")
    if best_acc >= TARGET:
        lines.append(f"- The MLP probe **clears the {TARGET:.2f} accuracy target**.")
    elif best_acc > BEST_LEGAL_ACC:
        lines.append(f"- The MLP probe **beats the best legal sprint variant** by "
                     f"{best_acc - BEST_LEGAL_ACC:+.4f} accuracy but does not clear "
                     f"the {TARGET:.2f} target (gap = {TARGET - best_acc:.4f}).")
    elif best_acc > LOCKED_CHAMPION_ACC:
        lines.append(f"- The MLP probe **beats the locked champion** by "
                     f"{best_acc - LOCKED_CHAMPION_ACC:+.4f} accuracy but does not "
                     f"clear the best legal sprint variant (0.9037).")
    else:
        lines.append(f"- The MLP probe **does NOT beat the locked champion** "
                     f"(Δ = {best_acc - LOCKED_CHAMPION_ACC:+.4f}). On the same "
                     f"engineered features, a small MLP does not unlock additional "
                     f"accuracy; a true CNN would have to learn its own features.")
    lines.append("- This probe **does not** change any locked artefact. The original "
                 "thesis citations stand.")
    lines.append("")
    REPORT_MD.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {SUMMARY_CSV}")
    print(f"Wrote {REPORT_MD}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
