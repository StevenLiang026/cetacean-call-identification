# Final model selection (research-grade)

> **Correction (October 2026, publication pass).** Gains in this file are computed against `baseline_mfcc_svm`
> = 0.8135 from an earlier run capped at 80 clips per class (530 recordings). On the 565 recordings used by the
> other rows the baseline is 0.8233, so the canonical model gains 5.3 points and the equal-weight ensemble 8.0.
> The baseline preset also has spectral-subtraction denoising switched on, while the canonical model has it off.
> See the top-level README, section 3.

## Decision

**Final model = `primary_template_gbdt_discriminative`**  
Macro accuracy = 0.8766, macro F1 = 0.8624 (`config_hash=fc30f1d6`).

## Did it clear the targets?

- Beats locked baseline `baseline_mfcc_svm` (0.8135): YES (Δ = +0.0631).
- Beats Night 2 champion `ablation_no_denoise` (0.8482): YES (Δ = +0.0284).

## Reproducible command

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
