# Run summary

> **Correction (October 2026, publication pass).** The DCLDE 2011 clips used here are 4 s windows cut
> from long source recordings, and folds were assigned per window, not per recording. In the 1,454-clip
> expanded manifest all 15 DCLDE source recordings have windows in all five folds; in the 1,125-clip
> DCLDE-only benchmark all 30 source recordings span several folds. The DCLDE-based numbers are therefore
> not valid generalisation estimates. See the top-level README, section 3.

## Macro metrics across runs (fold=macro rows)

| run_id | accuracy | precision_macro | recall_macro | f1_macro | n_samples |
|---|---:|---:|---:|---:|---:|
| baseline_mfcc_svm | 0.9769 | 0.9767 | 0.9765 | 0.9765 | 1125 |
| primary_template_gbdt_ensemble_equal | 0.9938 | 0.9939 | 0.9936 | 0.9937 | 1125 |

## Per-fold detail

| run_id | fold | accuracy | f1_macro | n_samples |
|---|---:|---:|---:|---:|
| baseline_mfcc_svm | 0 | 0.9690 | 0.9683 | 226 |
| baseline_mfcc_svm | 1 | 0.9867 | 0.9867 | 226 |
| baseline_mfcc_svm | 2 | 0.9778 | 0.9774 | 225 |
| baseline_mfcc_svm | 3 | 0.9733 | 0.9733 | 225 |
| baseline_mfcc_svm | 4 | 0.9776 | 0.9769 | 223 |
| primary_template_gbdt_ensemble_equal | 0 | 0.9867 | 0.9867 | 226 |
| primary_template_gbdt_ensemble_equal | 1 | 1.0000 | 1.0000 | 226 |
| primary_template_gbdt_ensemble_equal | 2 | 0.9956 | 0.9954 | 225 |
| primary_template_gbdt_ensemble_equal | 3 | 0.9911 | 0.9913 | 225 |
| primary_template_gbdt_ensemble_equal | 4 | 0.9955 | 0.9953 | 223 |

## Provenance
- Credit: *DCLDE 2011 workshop development and evaluation data (NOAA).*
- Runs: baseline_mfcc_svm, primary_template_gbdt_ensemble_equal
