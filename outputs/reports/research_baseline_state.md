# Research baseline state (frozen 2026-05-16 20:44:43)

> **Correction (October 2026, publication pass).** Gains in this file are computed against `baseline_mfcc_svm`
> = 0.8135 from an earlier run capped at 80 clips per class (530 recordings). On the 565 recordings used by the
> other rows the baseline is 0.8233, so the canonical model gains 5.3 points and the equal-weight ensemble 8.0.
> The baseline preset also has spectral-subtraction denoising switched on, while the canonical model has it off.
> See the top-level README, section 3.

This file is the **fixed reference point** for the research-grade method
optimization phase. Every subsequent run must be compared back to these
numbers and the baseline_mfcc_svm definition must not move.

## Source

- Snapshot taken from `outputs/metrics/summary_metrics.csv` immediately
  after the Night 2 defense hardening run.
- Pre-research outputs archived under
  `outputs/archive/pre_research_optimization_20260516/`.

## Configuration

- Dataset: full Hugging Face mirror `confit/wmms-parquet` (1697/1697 rows).
- Selected classes: 8 acoustically similar delphinids (52–114 each, total
  565 WAVs in `data/manifest.yaml`).
- Splits: `data/splits/seed_20260515_fold_assignments.csv` (5-fold
  species-stratified, seed=20260515).
- Clip length: 4.0 s @ 22 050 Hz.

## Locked numbers (5-fold macro)

| run_id | accuracy | f1_macro | role |
|---|---:|---:|---|
| `ablation_no_denoise` | **0.8482** | **0.8379** | **champion** (Night 2) |
| `baseline_mfcc_svm` | **0.8135** | **0.8038** | **baseline** (fixed; do not modify) |
| `primary_template_gbdt` | 0.8083 | 0.7998 | Night 2 primary (single-shift template features) |
| `ablation_no_template_features` | 0.7927 | 0.7831 | classifier-only ablation |

## Optimization targets

1. Final method **must** stably beat `baseline_mfcc_svm = 0.8135`.
2. Final method **should** beat the current champion `ablation_no_denoise = 0.8482`.
3. Research contribution must come from one or more of:
   discriminative template selection, aligned matching, fused acoustic
   features, classifier choice, denoise policy.
4. Failed variants are kept as evidence.

## Invariants for the optimization phase

- `baseline_mfcc_svm` definition is locked: MFCC mean/std + spectral
  centroid/bandwidth/rolloff/ZCR/RMS + SVC(rbf, C=2.0, gamma="scale") +
  light_denoise=on. Any change requires a separate run_id, not an edit
  to this baseline.
- Splits and seed are locked: `seed_20260515_fold_assignments.csv` is the
  only split file every comparison run reads.
- Class list is locked: the same 8 species in the same order.
- Raw audio stays outside the repo at
  `data/raw/watkins/extracted/`.
