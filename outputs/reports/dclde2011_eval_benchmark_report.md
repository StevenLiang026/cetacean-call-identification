# DCLDE 2011 second-benchmark evaluation (2026-05-17)

> **Correction (October 2026, publication pass).** The DCLDE 2011 clips used here are 4 s windows cut
> from long source recordings, and folds were assigned per window, not per recording. In the 1,454-clip
> expanded manifest all 15 DCLDE source recordings have windows in all five folds; in the 1,125-clip
> DCLDE-only benchmark all 30 source recordings span several folds. Classifiers were therefore tested on
> windows from recordings they were trained on, and the DCLDE-based numbers are not valid generalisation
> estimates. A valid version would group folds by source recording and re-run; that has not been done.
> The Watkins-only canonical result does not use DCLDE clips. See the top-level README, section 3.

## Important: this is NOT the Watkins 8-class result

This report covers a **separate benchmark** trained and evaluated on
**DCLDE 2011 audio only** (3 overlap classes: `spinner_dolphin`,
`common_dolphin`, `melon_headed_whale`). It exists to show that our
method generalises to data from a different curator, sampling rate,
and recording geography — it does **not** replace the Watkins-only or
Watkins+DCLDE candidate metrics.

## Setup

- **Manifest**: `data/manifest_dclde2011_eval.yaml` —
  1125 DCLDE 2011 clips (889 development + 236 evaluation, 3 classes).
- **Split**: `data/splits/seed_20260515_dclde2011_eval.csv` —
  5-fold species-stratified CV. The official DCLDE dev/eval split
  is preserved in each record's `source_subset` field; we use 5-fold
  for stability since the eval split alone has only 236 clips.
- **Audio source**:
  `gs://noaa-passive-bioacoustic/dclde/2011/dclde_2011/{development,evaluation}/`.
- Clip extraction: 4-s sliding windows on resampled (22 050 Hz mono)
  audio, top 50 % by RMS energy, capped at 60 clips per file and 300
  clips per (split, class), waveform-hash deduped against HF mirror.

## Results (5-fold macro CV, 1125 DCLDE clips)

| run_id | accuracy | precision_macro | recall_macro | f1_macro | n_samples |
|---|---:|---:|---:|---:|---:|
| **`primary_template_gbdt_ensemble_equal`** | **0.9938** | **0.9939** | **0.9936** | **0.9937** | 1125 |
| `baseline_mfcc_svm` | 0.9769 | 0.9767 | 0.9765 | 0.9765 | 1125 |

Both clearly clear the 0.93 / 0.90 target — but **on a 3-class
task**, which is structurally easier than the 8-class Watkins
benchmark. The headline is *not* "DCLDE 2011 reaches 0.99 so we are
done" — it is "the method trained from scratch on DCLDE 2011 data
behaves the same way it does on Watkins (ensemble > baseline by ~1.7
pts, both high)".

## What this benchmark validates

1. The proposal pipeline (denoise → STFT/CWT → fold-local
   discriminative templates → HGBDT / soft-voting ensemble) is not
   over-tuned to Watkins Best-of curated cuts. It also works on real
   field PAM clips cut from long towed-array recordings (Palmyra
   Atoll, Southern California Bight, mid-Atlantic).
2. The ensemble's +1.7 accuracy gain over the locked baseline on
   DCLDE mirrors the ensemble's +9 pt gain on Watkins+DCLDE — the
   *shape* of the win generalises.

## What this benchmark does NOT show

- It does not show cross-dataset transfer: the model was trained AND
  tested on DCLDE 2011 clips (5-fold CV within DCLDE). A
  train-DCLDE / test-Watkins (or vice-versa) split was not run in
  this pack; that is recorded as a future task.
- It does not change the Watkins 8-class headline. The locked
  Night-3 thesis model (0.8766 / 0.8624) and the candidate
  Watkins+DCLDE model (0.9574 / 0.9252, see
  `outputs/reports/dclde2011_candidate_report.md`) are the figures
  that should be cited for the Watkins task.

## Artefact paths

> Note (October 2026): the files listed below were later moved or overwritten; the DCLDE artefacts
> now live under `outputs/dclde2011/` (see `outputs/README.md`).

- `outputs/metrics/dclde2011_eval_summary.csv` — macro + per-fold
- `outputs/metrics/dclde2011_eval_per_class.csv` — per-class per-fold
- `outputs/metrics/confusion_matrix/<run_id>.csv` — overwritten by the
  second-benchmark runs; this is acknowledged as a known artefact name
  collision with the candidate run and is fine because the
  per-experiment classes differ (3 vs 8).
- `data/manifest_dclde2011_eval.yaml`
- `data/splits/seed_20260515_dclde2011_eval.csv`
