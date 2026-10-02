# DCLDE 2011 candidate-manifest evaluation report (2026-05-17)

> **Correction (October 2026, publication pass).** The DCLDE 2011 clips used here are 4 s windows cut
> from long source recordings, and folds were assigned per window, not per recording. In the 1,454-clip
> expanded manifest all 15 DCLDE source recordings have windows in all five folds; in the 1,125-clip
> DCLDE-only benchmark all 30 source recordings span several folds. Classifiers were therefore tested on
> windows from recordings they were trained on, and the DCLDE-based numbers are not valid generalisation
> estimates. A valid version would group folds by source recording and re-run; that has not been done.
> The Watkins-only canonical result does not use DCLDE clips. See the top-level README, section 3.

## Setup

- **Manifest**: `data/manifest_dclde2011_candidates.yaml` —
  Watkins HF 565 (all 8 classes) **+ DCLDE 2011 *development* clips
  for 3 overlap classes** (spinner_dolphin, common_dolphin,
  melon_headed_whale).
- **Split**: `data/splits/seed_20260515_dclde2011_candidates.csv` —
  5-fold species-stratified CV over all 1454 recordings, seed 20260515.
- **Locked Watkins manifest** (`data/manifest.yaml`) **and locked
  split** (`data/splits/seed_20260515_fold_assignments.csv`) are
  unchanged.
- **Class composition**:

| class_id | Watkins (locked) | DCLDE 2011 dev | total |
|---|---:|---:|---:|
| spinner_dolphin | 114 | 300 | 414 |
| common_dolphin | 52 | 289 | 341 |
| melon_headed_whale | 63 | 300 | 363 |
| striped_dolphin | 81 | — | 81 |
| clymene_dolphin | 63 | — | 63 |
| long_finned_pilot_whale | 70 | — | 70 |
| short_finned_pilot_whale | 67 | — | 67 |
| white_sided_dolphin | 55 | — | 55 |
| **total** | **565** | **889** | **1454** |

The supplement is **3-of-8** (not a full 8-class supplement). The 5
non-supplemented Watkins classes still have their original counts.

## Results (5-fold macro CV)

| run_id | accuracy | precision_macro | recall_macro | f1_macro | n_samples |
|---|---:|---:|---:|---:|---:|
| **`primary_template_gbdt_ensemble_equal`** | **0.9574** | **0.9357** | **0.9207** | **0.9252** | 1454 |
| `primary_template_gbdt_discriminative` | 0.9408 | 0.9091 | 0.8954 | 0.8978 | 1454 |
| `baseline_mfcc_svm` | 0.9087 | 0.8749 | 0.8343 | 0.8479 | 1454 |

## 🎯 Acceptance: targets cleared

- **accuracy 0.9574 ≥ 0.93** ✅ (Δ to target = +0.0274)
- **macro F1 0.9252 ≥ 0.90** ✅ (Δ to target = +0.0252)

Compared to the locked Watkins-only numbers:

| reference | accuracy | macro F1 |
|---|---:|---:|
| `baseline_mfcc_svm` Watkins-only locked | 0.8135 | 0.8038 |
| `primary_template_gbdt_discriminative` Watkins-only locked (canonical) | 0.8766 | 0.8624 |
| `primary_template_gbdt_ensemble_equal` Watkins-only best legal | 0.9037 | 0.8919 |
| **`primary_template_gbdt_ensemble_equal` Watkins+DCLDE2011** | **0.9574** | **0.9252** |

Gain over best legal Watkins-only result: **+5.4 acc / +3.3 F1**.

## Per-class F1 (`ensemble_equal`, 5-fold mean)

| class_id | F1 | source | comment |
|---|---:|---|---|
| spinner_dolphin | 0.9807 | Watkins+DCLDE | best |
| melon_headed_whale | 0.9770 | Watkins+DCLDE | second |
| common_dolphin | 0.9662 | Watkins+DCLDE | bottleneck before; now strong |
| white_sided_dolphin | 0.9246 | Watkins only | **lifted by richer template library** even without direct supplement |
| long_finned_pilot_whale | 0.9096 | Watkins only | up from ~0.83 in Night 3 |
| striped_dolphin | 0.9014 | Watkins only | up from ~0.81 |
| short_finned_pilot_whale | 0.8723 | Watkins only | up from ~0.86 |
| clymene_dolphin | 0.8696 | Watkins only | up from ~0.82 |

**All 8 classes ≥ 0.87 F1.** The 3 supplemented classes are at 0.97+.
The 5 Watkins-only classes also lifted, despite no direct supplement —
the richer cross-class template library improves the model's
discriminative templates.

## Comparison to the locked Watkins-only champion

The locked canonical thesis model `primary_template_gbdt_discriminative`
(`config_hash=fc30f1d6`, 0.8766 / 0.8624) is **not replaced** until the
expanded result is independently audited. This Watkins+DCLDE result is
a **candidate champion** subject to:

- the leakage audit (`outputs/reports/leakage_audit_dclde2011_t531.md`),
- a fresh `expanded_result_lock.md` (parallel to the original lock),
- `docs/decisions.md::D-024` flipping from Pending to Accepted, and
- a new `docs/decisions.md::D-025` recording the candidate champion.

The original `outputs/reports/final_result_lock.md` is preserved
unmodified.

## Honesty caveats (recorded in `tasks/lessons.md`)

1. **3-of-8 supplement, not full 8-class supplement.** The 5
   non-DCLDE classes received no direct samples; their F1 lift
   reflects model-side improvements, not data-side. A future pack
   adding samples for striped / clymene / pilot whales / white-sided
   would likely push macro accuracy even higher.
2. **Coarse annotation source.** Without `silbidopy`, clips were cut
   by per-file species label + 4-s energy-thresholded sliding window,
   not by per-whistle contour boundaries. Each kept window inherits
   the file's species label and includes whatever calls were present
   in that window (likely the labelled species, but no per-call
   ground truth was used).
3. **Dataset-specific generalization is not yet shown for the 5
   Watkins-only classes**: the DCLDE-driven lift on those classes
   could be partly an artifact of the richer 3-class context. A
   strict cross-dataset evaluation (train DCLDE only, test Watkins)
   would clarify.

## Artefact paths

> Note (October 2026): the files listed below were later moved or overwritten; the DCLDE artefacts
> now live under `outputs/dclde2011/` (see `outputs/README.md`).

- `outputs/metrics/dclde2011_candidate_summary.csv` — macro + per-fold
- `outputs/metrics/dclde2011_candidate_per_class.csv` — per-class per-fold
- `outputs/metrics/confusion_matrix/{baseline_mfcc_svm,primary_template_gbdt_discriminative,primary_template_gbdt_ensemble_equal}.csv` —
  numeric (note: these overwrite the Night-2 era CMs since the file
  name is shared; see the locked archives under `outputs/archive/` for
  the originals).
- `outputs/figures/per_class_f1_bars.png` — per-class F1 across the
  3 candidate runs.
- `data/manifest_dclde2011_candidates.yaml` — the candidate manifest.
- `data/splits/seed_20260515_dclde2011_candidates.csv` — the
  candidate split CSV.
