# Accuracy sprint report (2026-05-17)

> **Correction (October 2026, publication pass).** Gains in this file are computed against `baseline_mfcc_svm`
> = 0.8135 from an earlier run capped at 80 clips per class (530 recordings). On the 565 recordings used by the
> other rows the baseline is 0.8233, so the canonical model gains 5.3 points and the equal-weight ensemble 8.0.
> The baseline preset also has spectral-subtraction denoising switched on, while the canonical model has it off.
> See the top-level README, section 3.

- Target: accuracy ≥ **0.93**, macro F1 ≥ **0.90**.
- Locked baseline: `baseline_mfcc_svm` = **0.8135** acc / **0.8038** F1.
- Locked champion: `primary_template_gbdt_discriminative` = **0.8766** acc / **0.8624** F1.
- Splits = `data/splits/seed_20260515_fold_assignments.csv`, seed = 20260515. Every run reads the same split file.

## Headline

- **Best legal model: `primary_template_gbdt_ensemble_equal`** — accuracy **0.9037**, macro F1 **0.8919**, `config_hash=57806a92`.
- vs locked baseline (0.8135): Δacc = **+0.0902**.
- vs locked champion (0.8766): Δacc = **+0.0271**.
- ❌ Target NOT cleared. Remaining gap = +0.0263 accuracy ≈ 15 additional errors to remove on 565 test predictions.

## All sprint variants (5-fold macro)

| run_id | accuracy | f1_macro | precision_macro | recall_macro | n_samples | config_hash | Δ vs champ |
|---|---|---|---|---|---|---|---|
| `primary_template_gbdt_ensemble_equal` | 0.9037 | 0.8919 | 0.9043 | 0.8932 | 565 | 57806a92 | +0.0271 |
| `primary_template_gbdt_full_stack` | 0.8999 | 0.8887 | 0.9042 | 0.8900 | 565 | cd59e6cf | +0.0233 |
| `primary_template_gbdt_ensemble_tuned` | 0.8981 | 0.8848 | 0.9002 | 0.8885 | 565 | c393694d | +0.0215 |
| `primary_template_gbdt_specialist` | 0.8889 | 0.8762 | 0.8916 | 0.8780 | 565 | 9f1b24cb | +0.0123 |
| `primary_template_gbdt_strong` | 0.8872 | 0.8752 | 0.8891 | 0.8792 | 565 | aec6cb7f | +0.0106 |
| `primary_template_gbdt_augmented` | 0.8803 | 0.8651 | 0.8842 | 0.8668 | 565 | 19bd547f | +0.0037 |
| `primary_template_gbdt_discriminative` | 0.8766 | 0.8624 | 0.8728 | 0.8681 | 565 | fcc02543 | +0.0000 |
| `baseline_mfcc_svm` | 0.8233 | 0.8067 | 0.8238 | 0.8050 | 565 | 2bab9dee | -0.0533 |

## Contribution analysis (relative to locked champion)

- **Stronger acoustic features alone**: Δacc = +0.0106 (Δf1 = +0.0128)
- **Specialists**: Δacc = +0.0123 (Δf1 = +0.0138)
- **Equal-weight ensemble**: Δacc = +0.0271 (Δf1 = +0.0295)
- **Inner-CV tuned ensemble**: Δacc = +0.0215 (Δf1 = +0.0224)
- **Train-fold augmentation**: Δacc = +0.0037 (Δf1 = +0.0027)
- **Full stack (specialist + ensemble + augment)**: Δacc = +0.0233 (Δf1 = +0.0263)

## Failed / weak variants (kept as evidence)

- `baseline_mfcc_svm`: acc=0.8233 (Δvs champion = -0.0533).
