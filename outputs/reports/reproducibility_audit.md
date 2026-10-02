# Reproducibility audit (2026-05-17 06:18)

The locked best model `primary_template_gbdt_discriminative` was re-run from
scratch using the exact command in `final_result_lock.md` to confirm that
the locked numbers are reproducible on this machine.

## Setup

- Locked run completed 2026-05-17 03:08:12 (`config_hash=fc30f1d6`).
- Audit re-run completed 2026-05-17 06:17:52 (`config_hash=fc30f1d6`).
- Same code (no edits between runs), same manifest, same split CSV, same
  Python interpreter (`data/raw/watkins/.venv-work/`), same seed
  20260515. Audit output went to a separate sub-tree
  `outputs/reproducibility_check/` so the locked artefacts under `outputs/`
  were never overwritten.

## Comparison

Tolerance per pack: macro accuracy and macro F1 must agree within ±0.001.

| Metric | Locked | Re-run | Δ | Within ±0.001? |
|---|---:|---:|---:|:---:|
| accuracy        | 0.8766144295556060 | 0.8766144295556060 | 0.0e+00 | ✅ |
| precision_macro | 0.8727784152025790 | 0.8727784152025790 | 0.0e+00 | ✅ |
| recall_macro    | 0.8681100818900742 | 0.8681100818900742 | 0.0e+00 | ✅ |
| f1_macro        | 0.8624153804396407 | 0.8624153804396407 | 0.0e+00 | ✅ |
| n_samples       | 565                | 565                | 0       | ✅ |
| `config_hash`   | `fc30f1d6`         | `fc30f1d6`         | match   | ✅ |

## Result

**PASS — bit-exact reproduction across all four macro metrics.**

Every digit of every macro metric matches. The shared `RunCache`,
`StandardScaler` fit-on-train-only contract, fold-local template
construction, and `HistGradientBoostingClassifier(random_state=20260515)`
all produce a deterministic pipeline given the locked split file.

The audit does not modify the locked artefacts under
`outputs/metrics/research_method_summary.csv`; the re-run lives entirely
under `outputs/reproducibility_check/`.

## What this audit does NOT cover

- It does not re-validate the other 5 core sweep runs, the K sweep, the
  classifier sweep, or the denoise sweep. Those numbers stay locked at
  their first-run values. (Spot-checking any individual non-winner run
  uses the same reproduce pattern as above.)
- It does not validate cross-machine reproducibility — only this
  Windows + Python 3.14.4 + numpy/scipy installation. A different OS or
  BLAS could shift the last few digits without invalidating the result.

## Command used for the audit re-run

```powershell
python `
  scripts\run_experiment.py `
  --manifest data\manifest.yaml `
  --splits data\splits\seed_20260515_fold_assignments.csv `
  --runs primary_template_gbdt_discriminative `
  --folds 5 --max-per-class 120 `
  --summary-csv-name reproducibility_check_summary.csv `
  --per-class-csv-name reproducibility_check_per_class.csv `
  --outputs-root outputs\reproducibility_check `
  --no-template-figs
```
