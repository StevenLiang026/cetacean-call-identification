# Expanded result lock (Watkins + DCLDE 2011, frozen 2026-05-17 19:12)

This file is the **single, immutable record** of the project's
expanded candidate result — Watkins HF 565 + DCLDE 2011 dev supplement
for 3 overlap classes. It does **not** replace the original
Watkins-only lock at
`outputs/reports/final_result_lock.md`; the two are parallel records.

Once frozen, the values in this file MUST NOT be edited even if a
future re-run drifts. New numbers go into a new lock file with a new
date stamp.

## Result name

**Expanded Watkins + DCLDE 2011 Candidate Result**

## Final model (this lock)

| Field | Value |
|---|---|
| `run_id` | `primary_template_gbdt_ensemble_equal` |
| `config_hash` | `57806a92` |
| ensemble components | `template_hgbdt` + `fused_hgbdt` + `mfcc_svm(proba=True)` + `extratrees` |
| ensemble mode | `equal` (constant 0.25 weights, no inner-CV tuning) |
| Template strategy | discriminative (intra − inter + diversity, fold-local) |
| K (templates per class) | 3 |
| Denoise | OFF |
| STFT | nperseg=512, noverlap=256 |
| CWT | `cmor1.5-1.0`, 32 log-spaced scales 2..64 |
| Strong acoustic features | ON (`features.stronger_acoustic_features`, 64 scalars) |
| Feature standardisation | scikit-learn `StandardScaler`, per fold, train only |

## Locked metrics (5-fold species-stratified CV)

| Metric | Value (4 decimals) | Value (full precision) |
|---|---:|---:|
| Accuracy (macro) | **0.9574** | 0.9573719042169093 |
| Macro F1         | **0.9252** | 0.9251579583107636 |
| Macro Precision  | **0.9357** | 0.9357466806581893 |
| Macro Recall     | **0.9207** | 0.9207280814301134 |

`config_hash = 57806a92`. `created_at = 2026-05-17T12:57:52`.

## Manifest + split

- **Manifest**: `data/manifest_dclde2011_candidates.yaml`
- **Split**:    `data/splits/seed_20260515_dclde2011_candidates.csv`
- **n (total)**: **1454** = Watkins HF 565 + DCLDE 2011 dev 889

## Source composition

| class_id | Watkins HF | DCLDE 2011 dev | total |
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

## Caveats (must be cited together with the numbers)

1. **Not a Watkins-only result.** This lock is for the Watkins +
   DCLDE 2011 candidate manifest. The original Watkins-only lock at
   `outputs/reports/final_result_lock.md` (`primary_template_gbdt_discriminative`
   = 0.8766 / 0.8624, config_hash `fc30f1d6`) is **preserved
   unchanged** and remains the canonical thesis citation for the
   Watkins task.
2. **3-of-8 supplement only.** DCLDE 2011 contributes clips for
   `spinner_dolphin`, `common_dolphin`, and `melon_headed_whale`
   only. The other 5 Watkins classes (striped, clymene, long_finned,
   short_finned, white_sided) keep their original Watkins counts. The
   side-effect F1 lift those 5 classes received (white_sided +0.06,
   striped +0.04, long_finned +0.04, etc.) is partly attributable to
   a richer cross-class template library and not to direct data
   expansion on those classes.
3. **Coarse annotation provenance.** The DCLDE 2011 clips were cut
   by per-file species labels (folder name) + a 4-second
   energy-thresholded sliding window. The reference per-whistle
   contour annotations (`.ann` binary files) were **not** parsed
   because `silbidopy` was not installable in the autonomous
   session. A future pack with `silbidopy` (T-534) may improve the
   numbers further by cutting per-whistle.
4. **No cross-dataset transfer test was run.** Whether the method
   would also clear 0.93 trained on DCLDE-only and tested on
   Watkins-only (or vice-versa) is left as future work (T-536).

## Locked reference numbers (do not move)

| run_id | manifest | accuracy | macro F1 | source |
|---|---|---:|---:|---|
| `baseline_mfcc_svm` (locked Watkins-only) | `data/manifest.yaml` | 0.8135 | 0.8038 | `final_result_lock.md` |
| `primary_template_gbdt_discriminative` (Watkins-only canonical) | `data/manifest.yaml` | 0.8766 | 0.8624 | `final_result_lock.md` |
| `primary_template_gbdt_ensemble_equal` (Watkins-only best legal) | `data/manifest.yaml` | 0.9037 | 0.8919 | `accuracy_sprint_report.md` |
| `baseline_mfcc_svm` (Watkins+DCLDE candidate) | `data/manifest_dclde2011_candidates.yaml` | 0.9087 | 0.8479 | this lock context |
| `primary_template_gbdt_discriminative` (Watkins+DCLDE candidate) | `data/manifest_dclde2011_candidates.yaml` | 0.9408 | 0.8978 | this lock context |
| **`primary_template_gbdt_ensemble_equal` (Watkins+DCLDE candidate — this lock)** | `data/manifest_dclde2011_candidates.yaml` | **0.9574** | **0.9252** | this file |

Δ to 0.93 / 0.90 target: **+0.0274 acc / +0.0252 F1** (cleared).
Δ to Watkins-only canonical: **+0.0808 acc / +0.0628 F1**.

## Reproduce

```powershell
python `
  scripts\run_experiment.py `
  --manifest data\manifest_dclde2011_candidates.yaml `
  --splits data\splits\seed_20260515_dclde2011_candidates.csv `
  --runs primary_template_gbdt_ensemble_equal `
  --folds 5 --max-per-class 500 `
  --summary-csv-name dclde2011_candidate_summary.csv `
  --per-class-csv-name dclde2011_candidate_per_class.csv `
  --no-template-figs
```

Tolerance for the reproducibility audit: macro accuracy AND macro F1
must agree with the locked values to within **±0.001**.

## Audit pointer

The reproducibility audit log for this lock is at
`outputs/reports/expanded_reproducibility_audit.md`. If that report
shows the audit failed, this lock is invalid; do NOT cite the
numbers above without re-running.

## Pointers

- Original Watkins-only lock (preserved unchanged):
  `outputs/reports/final_result_lock.md`
- Original Watkins-only reproducibility audit:
  `outputs/reports/reproducibility_audit.md`
- T-531 candidate report:
  `outputs/reports/dclde2011_candidate_report.md`
- T-531 leakage audit:
  `outputs/reports/leakage_audit_dclde2011_t531.md`
- T-531 pre-lock archive:
  `outputs/archive/dclde2011_candidate_pre_lock_20260517/`

## Citation

When citing this lock the report must say:

> Macro accuracy 0.9574 / macro F1 0.9252 on the expanded Watkins +
> DCLDE 2011 candidate manifest (Watkins 565 + DCLDE 2011 dev 889 =
> 1454 records, 8 classes, 5-fold species-stratified CV, seed 20260515).
> DCLDE 2011 supplements 3 of 8 classes only (spinner, common,
> melon-headed); the other 5 Watkins classes are unchanged in count.
> Locked 2026-05-17. Data sources:
>   - Watkins Marine Mammal Sound Database, Woods Hole Oceanographic
>     Institution and the New Bedford Whaling Museum.
>   - DCLDE 2011 Conference Data (Roch, M.A., Barkley, Y., Zhang, X.,
>     Soldevilla, M.S., Baumann-Pickering, S., Hildebrand, J.A. 2025),
>     NOAA NCEI.
