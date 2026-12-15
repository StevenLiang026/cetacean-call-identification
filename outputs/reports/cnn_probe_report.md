# Neural-network probe (2026-05-17)

> **Correction (October 2026, publication pass).** Gains in this file are computed against `baseline_mfcc_svm`
> = 0.8135 from an earlier run capped at 80 clips per class (530 recordings). On the 565 recordings used by the
> other rows the baseline is 0.8233, so the canonical model gains 5.3 points and the equal-weight ensemble 8.0.
> The baseline preset also has spectral-subtraction denoising switched on, while the canonical model has it off.
> See the top-level README, section 3.

> **Correction (December 2026).** The probe's features are those of `primary_template_gbdt_strong` (templates
> plus the 64-feature acoustic block), not the canonical model's. On that feature set HistGradientBoosting reaches
> an accuracy of 0.8872 (`outputs/metrics/accuracy_sprint_summary.csv`), so like for like the best MLP is 3.6
> accuracy points lower. The -0.0256 in the verdict compares its accuracy with the canonical model's 0.8766, which
> uses different features.

PyTorch was not installed in the project venv at that point, so the CPU-only probe uses scikit-learn's `MLPClassifier` on the locked champion's feature set (`discriminative templates` + `strong acoustic features`). This is **not** a convolutional architecture — it is a fully-connected MLP upper bound. Treat it as: 'can a small neural network on the same engineered features beat the GBDT champion?'.

## Setup

- Splits: locked `data/splits/seed_20260515_fold_assignments.csv`.
- Features: same as `primary_template_gbdt_strong` (discriminative templates K=3 + strong-acoustic 64-scalar block).
- StandardScaler fit on outer training fold only.
- MLPClassifier early-stopping on inner 15% of training data; test fold untouched until prediction.
- random_state = 20260515.

## Variants

| variant | hidden layers | max_iter |
|---|---|---:|
| `mlp_small` | (64,) | 400 |
| `mlp_medium` | (128, 64) | 600 |
| `mlp_wide` | (256, 128) | 800 |

## Per-fold + macro results

| variant | fold | accuracy | f1_macro | n | wall_s |
|---|---:|---:|---:|---:|---:|
| `mlp_small` | 0 | 0.8000 | 0.7938 | 115 | 0.1 |
| `mlp_small` | 1 | 0.8468 | 0.8431 | 111 | 0.2 |
| `mlp_small` | 2 | 0.7739 | 0.7597 | 115 | 0.1 |
| `mlp_small` | 3 | 0.7619 | 0.7139 | 105 | 0.1 |
| `mlp_small` | 4 | 0.7563 | 0.7597 | 119 | 0.1 |
| **`mlp_small`** | **macro** | **0.7878** | **0.7740** | 565 | 0.6 |
| `mlp_medium` | 0 | 0.8696 | 0.8593 | 115 | 0.2 |
| `mlp_medium` | 1 | 0.8378 | 0.8317 | 111 | 0.2 |
| `mlp_medium` | 2 | 0.8696 | 0.8567 | 115 | 0.2 |
| `mlp_medium` | 3 | 0.7429 | 0.6811 | 105 | 0.1 |
| `mlp_medium` | 4 | 0.8067 | 0.8012 | 119 | 0.1 |
| **`mlp_medium`** | **macro** | **0.8253** | **0.8060** | 565 | 0.9 |
| `mlp_wide` | 0 | 0.8522 | 0.8436 | 115 | 0.3 |
| `mlp_wide` | 1 | 0.8468 | 0.8419 | 111 | 0.2 |
| `mlp_wide` | 2 | 0.8783 | 0.8637 | 115 | 0.3 |
| `mlp_wide` | 3 | 0.7619 | 0.7109 | 105 | 0.3 |
| `mlp_wide` | 4 | 0.9160 | 0.9128 | 119 | 0.3 |
| **`mlp_wide`** | **macro** | **0.8510** | **0.8346** | 565 | 1.5 |

## Comparison to locked references

| reference | accuracy | macro F1 |
|---|---:|---:|
| target | **0.9300** | **0.9000** |
| baseline_mfcc_svm (locked) | 0.8135 | 0.8038 |
| primary_template_gbdt_discriminative (locked champion) | 0.8766 | 0.8624 |
| primary_template_gbdt_ensemble_equal (best legal sprint) | 0.9037 | 0.8919 |
| **best MLP probe (`mlp_wide`)** | **0.8510** | **0.8346** |

## Verdict

- The MLP probe **does NOT beat the locked champion** (Δ = -0.0256). On the same engineered features, a small MLP does not unlock additional accuracy; a true CNN would have to learn its own features.
- This probe **does not** change any locked artefact. The original thesis citations stand.

---

## PyTorch CNN (real CNN, CPU-only) — 2026-05-17

After the MLP fallback above, PyTorch 2.12.0+cpu was installed into the venv and a small fold-local CNN was trained on the same locked 5-fold split.

**Architecture**: Conv(1→32,3) → BN → ReLU → MaxPool ×2 → Conv(32→64,3) → BN → ReLU → MaxPool ×2 → Conv(64→128,3) → BN → ReLU → AdaptiveAvgPool → Linear(128→64) → ReLU → Dropout(0.3) → Linear(64→8).

**Input**: STFT log-magnitude spectrogram resized to 64×128, per-image standardisation; no test-fold statistics ever touch training.

**Training**: AdamW(lr=1e-3, wd=1e-4), CosineAnnealingLR, CE loss with inverse-frequency class weights from the inner training fold only. Train-only augmentation: time-shift ±8 bins, freq-shift ±2 bins, SpecAugment-style freq + time masks. Inner-val = stratified 15% of the training fold. Early stopping (patience=12) on inner-val accuracy.
**Seed = 20260515**.

### Per-fold results

| fold | accuracy | f1_macro | n | epochs | best_val_acc | wall_s |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | 0.6261 | 0.5991 | 115 | 60 | 0.6508 | 110.2 |
| 1 | 0.6306 | 0.6158 | 111 | 60 | 0.7692 | 93.0 |
| 2 | 0.6087 | 0.5635 | 115 | 28 | 0.5873 | 44.2 |
| 3 | 0.4667 | 0.3920 | 105 | 19 | 0.5692 | 30.1 |
| 4 | 0.7059 | 0.6757 | 119 | 60 | 0.7903 | 92.9 |
| **macro** | **0.6076** | **0.5692** | 565 | — | 0.6734 (mean) | 370.4 |

### Comparison to locked references

| reference | accuracy | macro F1 |
|---|---:|---:|
| target | **0.9300** | **0.9000** |
| baseline_mfcc_svm (locked) | 0.8135 | 0.8038 |
| primary_template_gbdt_discriminative (locked champion) | 0.8766 | 0.8624 |
| primary_template_gbdt_ensemble_equal (best legal sprint) | 0.9037 | 0.8919 |
| **PyTorch CNN** | **0.6076** | **0.5692** |

### Verdict

- The CNN sits **below the locked baseline** (0.6076 vs 0.8135). At 565 recordings, learning convolutional features from scratch does not pay off.
- The CNN result **does not** change any locked artefact. It is reported as an exploratory probe.

