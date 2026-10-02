# Final result lock (Night 3, frozen 2026-05-17 06:13)

This file is the **single, immutable record** of the project's final
research-grade model. Every downstream deliverable (thesis chapter,
defense slides, conference figures) cites the numbers below.

Once locked, the values in this file MUST NOT be edited even if a future
run produces slightly different metrics due to library updates or
non-determinism. New numbers go into a new lock file with a new date
stamp; this one is the historical record.

## Final model

| Field | Value |
|---|---|
| `run_id` | `primary_template_gbdt_discriminative` |
| `config_hash` | `fc30f1d6` |
| Template strategy | discriminative (intra − inter + diversity, fold-local greedy) |
| K (templates per class) | 3 |
| Denoise | OFF |
| STFT | nperseg=512, noverlap=256 |
| CWT | `cmor1.5-1.0`, 32 log-spaced scales 2..64 |
| Template-match shifts | time ∈ {-8,-4,-2,0,2,4,8} bins (1-D shift) |
| Classifier | `HistGradientBoostingClassifier(max_iter=200, learning_rate=0.08)` |
| Feature standardisation | scikit-learn `StandardScaler` |
| Diversity weight | 0.5 |

## Locked metrics (5-fold species-stratified CV)

| Metric | Value |
|---|---:|
| Accuracy (macro) | **0.8766** |
| Macro F1         | **0.8624** |
| Macro Precision  | **0.8728** |
| Macro Recall     | **0.8681** |

## Experimental protocol

- **Dataset**: Watkins Marine Mammal Sound Database (Woods Hole
  Oceanographic Institution + New Bedford Whaling Museum). Local copy
  pulled from the `confit/wmms-parquet` Hugging Face mirror; full
  snapshot = 1697 of 1697 rows.
- **Classes**: 8 acoustically similar delphinids — Spinner Dolphin
  (`spinner_dolphin`), Striped Dolphin, Long-Finned Pilot Whale,
  Short-Finned Pilot Whale, Clymene Dolphin, Melon Headed Whale,
  White-sided Dolphin, Common Dolphin.
- **Recordings used**: **565** (52–114 per class).
- **Splits**: 5-fold species-stratified CV from
  `data/splits/seed_20260515_fold_assignments.csv`. Seed = 20260515.
- **Clip length**: 4.0 s; resampled to 22 050 Hz.
- **Cross-fold contract**: templates and feature scaler are fit **only**
  on the training fold; the test fold is touched only at prediction time.

## Locked reference numbers (frozen, do not move)

| run_id | accuracy | macro F1 | source |
|---|---:|---:|---|
| `baseline_mfcc_svm` (Night 2, max-per-class=80) | 0.8135 | 0.8038 | `outputs/archive/night1_20260515/metrics/summary_metrics.csv` |
| `baseline_mfcc_svm` (Night 3 within-sweep, max-per-class=120) | 0.8233 | 0.8067 | `outputs/metrics/research_method_summary.csv` |
| `ablation_no_denoise` (Night 2 champion) | 0.8482 | 0.8379 | `outputs/archive/night1_20260515/metrics/summary_metrics.csv` |
| `primary_template_gbdt_discriminative` (winner) | **0.8766** | **0.8624** | `outputs/metrics/research_method_summary.csv` |

Delta of winner vs locked baseline = **+0.0631 accuracy / +0.0586 F1**.
Delta of winner vs Night 2 champion = **+0.0284 accuracy / +0.0245 F1**.

## Reproduce

```powershell
python `
  scripts\run_experiment.py `
  --manifest data\manifest.yaml `
  --splits data\splits\seed_20260515_fold_assignments.csv `
  --runs primary_template_gbdt_discriminative `
  --folds 5 --max-per-class 120 `
  --summary-csv-name research_method_summary.csv `
  --per-class-csv-name research_per_class.csv
```

Tolerance for re-runs: macro accuracy and macro F1 must agree with the
locked values to within ±0.001. See `outputs/reports/reproducibility_audit.md`
for the audit log.

## Archive pointers

- `outputs/archive/night1_20260515/` — Night 1 outputs (partial mirror).
- `outputs/archive/pre_research_optimization_20260516/` — Night 2 outputs (full mirror, multi-template).
- `outputs/archive/night3_final_20260517/` — Night 3 outputs (research-grade winner — this lock file's source).

## Citation

Any use of the data must include:

> Watkins Marine Mammal Sound Database, Woods Hole Oceanographic
> Institution and the New Bedford Whaling Museum.

The mirror is **not** cited in the thesis; only the original curators are.
