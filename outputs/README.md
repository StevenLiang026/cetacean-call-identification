# Outputs map

Generated in the publication pass from the confusion matrices themselves. Accuracy figures in the CSVs
and reports are per-fold values averaged over the folds; rows labelled `macro` hold that average, not a
class-balanced accuracy.

| directory | contents |
|---|---|
| `metrics/`, `figures/`, `reports/` | sweeps, sprint, probes and reports of the May 2026 runs |
| `reproduce_watkins_only/`, `reproducibility_check/` | re-runs of the canonical Watkins model (bit-exact) |
| `baseline_recheck/` | re-run of the MFCC + SVM baseline on the 565 Watkins recordings |
| `expanded_repro_check/` | re-run of the expanded Watkins + DCLDE ensemble (leaky; see README section 3) |
| `dclde2011/` | DCLDE-based artefacts that had overwritten same-named Watkins files; moved here |

Several files under `metrics/`, `figures/` and `reports/` were written by later DCLDE runs under the same
run-id names as Watkins results. Those were moved to `dclde2011/`, and the Watkins versions of the canonical
and baseline confusion matrices, the per-class F1 figure and the canonical template list were restored from
`reproduce_watkins_only/` and `baseline_recheck/`. Development figures that draw a reference line at 0.8135
use the earlier 530-recording baseline.

Confusion matrices that exist only as figures: `figures/final_confusion_matrix.png` is the canonical model
(565 recordings); `figures/accuracy_sprint_confusion_matrix.png` is the equal-weight ensemble (565);
`figures/confusion_matrix.png` is a copy of the 530-recording `primary_template_gbdt` matrix. The table lists
every confusion-matrix CSV.

| confusion matrix | recordings | classes | data |
|---|---:|---:|---|
| `baseline_recheck/metrics/confusion_matrix/baseline_mfcc_svm.csv` | 565 | 8 | Watkins, 565 recordings (locked folds) |
| `dclde2011/eval_3class/metrics/confusion_matrix/baseline_mfcc_svm.csv` | 1125 | 3 | DCLDE 2011 3-class benchmark (recording-level leakage; not an estimate) |
| `dclde2011/eval_3class/metrics/confusion_matrix/primary_template_gbdt_ensemble_equal.csv` | 1125 | 3 | DCLDE 2011 3-class benchmark (recording-level leakage; not an estimate) |
| `dclde2011/expanded_8class/metrics/confusion_matrix/primary_template_gbdt_discriminative.csv` | 1454 | 8 | Watkins + DCLDE 2011 expanded run (recording-level leakage; not an estimate) |
| `expanded_repro_check/metrics/confusion_matrix/primary_template_gbdt_ensemble_equal.csv` | 1454 | 8 | Watkins + DCLDE 2011 expanded run (recording-level leakage; not an estimate) |
| `metrics/confusion_matrix/ablation_no_denoise.csv` | 530 | 8 | Watkins, earlier run capped at 80 clips per class (530 recordings) |
| `metrics/confusion_matrix/ablation_no_template_features.csv` | 530 | 8 | Watkins, earlier run capped at 80 clips per class (530 recordings) |
| `metrics/confusion_matrix/baseline_mfcc_svm.csv` | 565 | 8 | Watkins, 565 recordings (locked folds) |
| `metrics/confusion_matrix/cnn_probe_pytorch.csv` | 565 | 8 | Watkins, 565 recordings (locked folds) |
| `metrics/confusion_matrix/primary_template_gbdt.csv` | 530 | 8 | Watkins, earlier run capped at 80 clips per class (530 recordings) |
| `metrics/confusion_matrix/primary_template_gbdt_aligned.csv` | 565 | 8 | Watkins, 565 recordings (locked folds) |
| `metrics/confusion_matrix/primary_template_gbdt_augmented.csv` | 565 | 8 | Watkins, 565 recordings (locked folds) |
| `metrics/confusion_matrix/primary_template_gbdt_discriminative.csv` | 565 | 8 | Watkins, 565 recordings (locked folds) |
| `metrics/confusion_matrix/primary_template_gbdt_discriminative__denoise_off.csv` | 565 | 8 | Watkins, 565 recordings (locked folds) |
| `metrics/confusion_matrix/primary_template_gbdt_discriminative__denoise_on.csv` | 565 | 8 | Watkins, 565 recordings (locked folds) |
| `metrics/confusion_matrix/primary_template_gbdt_discriminative__gbdt_classic.csv` | 565 | 8 | Watkins, 565 recordings (locked folds) |
| `metrics/confusion_matrix/primary_template_gbdt_discriminative__hgbdt.csv` | 565 | 8 | Watkins, 565 recordings (locked folds) |
| `metrics/confusion_matrix/primary_template_gbdt_discriminative__K3.csv` | 565 | 8 | Watkins, 565 recordings (locked folds) |
| `metrics/confusion_matrix/primary_template_gbdt_discriminative__K5.csv` | 565 | 8 | Watkins, 565 recordings (locked folds) |
| `metrics/confusion_matrix/primary_template_gbdt_discriminative__K7.csv` | 565 | 8 | Watkins, 565 recordings (locked folds) |
| `metrics/confusion_matrix/primary_template_gbdt_discriminative__rf.csv` | 565 | 8 | Watkins, 565 recordings (locked folds) |
| `metrics/confusion_matrix/primary_template_gbdt_ensemble_tuned.csv` | 565 | 8 | Watkins, 565 recordings (locked folds) |
| `metrics/confusion_matrix/primary_template_gbdt_full_stack.csv` | 565 | 8 | Watkins, 565 recordings (locked folds) |
| `metrics/confusion_matrix/primary_template_gbdt_fused.csv` | 565 | 8 | Watkins, 565 recordings (locked folds) |
| `metrics/confusion_matrix/primary_template_gbdt_fused_aligned.csv` | 565 | 8 | Watkins, 565 recordings (locked folds) |
| `metrics/confusion_matrix/primary_template_gbdt_fused_aligned__K3.csv` | 565 | 8 | Watkins, 565 recordings (locked folds) |
| `metrics/confusion_matrix/primary_template_gbdt_fused_aligned__K5.csv` | 565 | 8 | Watkins, 565 recordings (locked folds) |
| `metrics/confusion_matrix/primary_template_gbdt_fused_aligned__K7.csv` | 565 | 8 | Watkins, 565 recordings (locked folds) |
| `metrics/confusion_matrix/primary_template_gbdt_no_denoise.csv` | 565 | 8 | Watkins, 565 recordings (locked folds) |
| `metrics/confusion_matrix/primary_template_gbdt_specialist.csv` | 565 | 8 | Watkins, 565 recordings (locked folds) |
| `metrics/confusion_matrix/primary_template_gbdt_strong.csv` | 565 | 8 | Watkins, 565 recordings (locked folds) |
| `reproduce_watkins_only/metrics/confusion_matrix/primary_template_gbdt_discriminative.csv` | 565 | 8 | Watkins, 565 recordings (locked folds) |
| `reproducibility_check/metrics/confusion_matrix/primary_template_gbdt_discriminative.csv` | 565 | 8 | Watkins, 565 recordings (locked folds) |
