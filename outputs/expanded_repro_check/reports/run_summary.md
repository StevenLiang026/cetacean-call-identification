# Run summary

> **Correction (October 2026, publication pass).** The DCLDE 2011 clips used here are 4 s windows cut
> from long source recordings, and folds were assigned per window, not per recording. In the 1,454-clip
> expanded manifest all 15 DCLDE source recordings have windows in all five folds; in the 1,125-clip
> DCLDE-only benchmark all 30 source recordings span several folds. The DCLDE-based numbers are therefore
> not valid generalisation estimates. See the top-level README, section 3.

## Macro metrics across runs (fold=macro rows)

| run_id | accuracy | precision_macro | recall_macro | f1_macro | n_samples |
|---|---:|---:|---:|---:|---:|
| primary_template_gbdt_ensemble_equal | 0.9574 | 0.9357 | 0.9207 | 0.9252 | 1454 |

## Per-fold detail

| run_id | fold | accuracy | f1_macro | n_samples |
|---|---:|---:|---:|---:|
| primary_template_gbdt_ensemble_equal | 0 | 0.9558 | 0.9271 | 294 |
| primary_template_gbdt_ensemble_equal | 1 | 0.9589 | 0.9327 | 292 |
| primary_template_gbdt_ensemble_equal | 2 | 0.9519 | 0.9256 | 291 |
| primary_template_gbdt_ensemble_equal | 3 | 0.9585 | 0.9080 | 289 |
| primary_template_gbdt_ensemble_equal | 4 | 0.9618 | 0.9322 | 288 |

## Provenance
- Credit: *Watkins Marine Mammal Sound Database, Woods Hole Oceanographic Institution and the New Bedford Whaling Museum.*
- Runs: primary_template_gbdt_ensemble_equal
