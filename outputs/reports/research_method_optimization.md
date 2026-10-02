# Research-grade method optimization (2026-05-16)

> **Correction (October 2026, publication pass).** Gains in this file are computed against `baseline_mfcc_svm`
> = 0.8135 from an earlier run capped at 80 clips per class (530 recordings). On the 565 recordings used by the
> other rows the baseline is 0.8233, so the canonical model gains 5.3 points and the equal-weight ensemble 8.0.
> The baseline preset also has spectral-subtraction denoising switched on, while the canonical model has it off.
> See the top-level README, section 3.

This report aggregates the full research-grade optimization sweep run after the Night 2 hardening. All comparisons use the locked baseline (`baseline_mfcc_svm` = 0.8135 accuracy / 0.8038 F1) and the locked split file `data/splits/seed_20260515_fold_assignments.csv` (seed = 20260515).

## Reference points (locked, do not modify)

- **Baseline**: `baseline_mfcc_svm` = 0.8135 accuracy / 0.8038 macro F1
- **Night 2 champion**: `ablation_no_denoise` = 0.8482 accuracy / 0.8379 macro F1

## Core method sweep (6 runs)

| run_id | accuracy | f1_macro | precision_macro | recall_macro | n | config_hash |
|---|---|---|---|---|---|---|
| `primary_template_gbdt_discriminative` | 0.8766 | 0.8624 | 0.8728 | 0.8681 | 565 | fc30f1d6 |
| `primary_template_gbdt_fused` | 0.8765 | 0.8622 | 0.8713 | 0.8664 | 565 | 751795de |
| `primary_template_gbdt_no_denoise` | 0.8719 | 0.8609 | 0.8699 | 0.8654 | 565 | 089a655e |
| `primary_template_gbdt_aligned` | 0.8650 | 0.8510 | 0.8637 | 0.8529 | 565 | f487d8f6 |
| `primary_template_gbdt_fused_aligned` | 0.8568 | 0.8411 | 0.8525 | 0.8476 | 565 | 0c09e0a0 |
| `baseline_mfcc_svm` | 0.8233 | 0.8067 | 0.8238 | 0.8050 | 565 | cc7288ad |

## Template-K sweep

| run_id | accuracy | f1_macro | precision_macro | recall_macro | n | config_hash |
|---|---|---|---|---|---|---|
| `primary_template_gbdt_discriminative__K3` | 0.8766 | 0.8624 | 0.8728 | 0.8681 | 565 | 89aeb215 |
| `primary_template_gbdt_discriminative__K5` | 0.8641 | 0.8508 | 0.8587 | 0.8587 | 565 | 48b9189f |
| `primary_template_gbdt_discriminative__K7` | 0.8625 | 0.8482 | 0.8593 | 0.8549 | 565 | 45c0c022 |
| `primary_template_gbdt_fused_aligned__K7` | 0.8622 | 0.8458 | 0.8542 | 0.8530 | 565 | 25e1dbaf |
| `primary_template_gbdt_fused_aligned__K5` | 0.8588 | 0.8418 | 0.8523 | 0.8466 | 565 | f28afb08 |
| `primary_template_gbdt_fused_aligned__K3` | 0.8568 | 0.8411 | 0.8525 | 0.8476 | 565 | 64489757 |

## Classifier sweep on best feature set

| run_id | accuracy | f1_macro | precision_macro | recall_macro | n | config_hash |
|---|---|---|---|---|---|---|
| `primary_template_gbdt_discriminative__hgbdt` | 0.8766 | 0.8624 | 0.8728 | 0.8681 | 565 | 9c6a488c |
| `primary_template_gbdt_discriminative__rf` | 0.8505 | 0.8335 | 0.8426 | 0.8389 | 565 | 583d0423 |
| `primary_template_gbdt_discriminative__gbdt_classic` | 0.8256 | 0.8111 | 0.8268 | 0.8159 | 565 | 3cc6d7ff |

## Denoise variant sweep

| run_id | accuracy | f1_macro | precision_macro | recall_macro | n | config_hash |
|---|---|---|---|---|---|---|
| `primary_template_gbdt_discriminative__denoise_off` | 0.8766 | 0.8624 | 0.8728 | 0.8681 | 565 | 21726206 |
| `primary_template_gbdt_discriminative__denoise_on` | 0.8270 | 0.8094 | 0.8323 | 0.8088 | 565 | d717f636 |

## Contribution analysis

- **Discriminative templates** (discriminative vs greedy at K=3): Δacc = +0.0047 (Δf1 = +0.0015)
- **Aligned matching** (aligned vs non-aligned, both greedy): Δacc = -0.0069 (Δf1 = -0.0099)
- **Fused acoustic features** (fused vs discriminative-only, both discriminative templates): Δacc = -0.0001 (Δf1 = -0.0002)
- **Fused + aligned** (both vs fused-only): Δacc = -0.0197 (Δf1 = -0.0210)
- **Combined research effect** (best research vs Night 2 primary): n/a

**Winner of the core sweep:** `primary_template_gbdt_discriminative` with accuracy 0.8766 (macro F1 0.8624).

## Failed / weak variants kept as evidence

- `baseline_mfcc_svm`: accuracy 0.8233 (above baseline, below Night 2 champion).
- `primary_template_gbdt_fused_aligned`: accuracy 0.8568 (above baseline, above Night 2 champion).
