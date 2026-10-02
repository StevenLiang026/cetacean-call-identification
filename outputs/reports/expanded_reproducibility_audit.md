# Expanded reproducibility audit (2026-05-17 19:38)

> **Correction (October 2026, publication pass).** The DCLDE 2011 clips used here are 4 s windows cut
> from long source recordings, and folds were assigned per window, not per recording. In the 1,454-clip
> expanded manifest all 15 DCLDE source recordings have windows in all five folds; in the 1,125-clip
> DCLDE-only benchmark all 30 source recordings span several folds. The DCLDE-based numbers are therefore
> not valid generalisation estimates. See the top-level README, section 3.

The expanded Watkins + DCLDE 2011 candidate champion
`primary_template_gbdt_ensemble_equal` was re-run from scratch to
confirm the numbers in
`outputs/reports/expanded_result_lock.md` are reproducible on this
machine.

## Setup

- Locked run completed 2026-05-17 12:57:52 (`config_hash = 57806a92`).
- Audit re-run completed 2026-05-17 19:38:15 (`config_hash = 57806a92`).
- Same code, same `data/manifest_dclde2011_candidates.yaml`, same
  split CSV `data/splits/seed_20260515_dclde2011_candidates.csv`, same
  Python interpreter (`data/raw/watkins/.venv-work/`), same
  seed 20260515.
- Audit output went to a separate sub-tree
  `outputs/expanded_repro_check/metrics/expanded_repro_check_summary.csv`
  so the locked artefacts under `outputs/metrics/dclde2011_candidate_summary.csv`
  were never overwritten.

## Comparison

Tolerance per pack: macro accuracy AND macro F1 must agree within ±0.001.

| Metric | Locked (T-531) | Re-run (audit) | Δ | Within ±0.001? |
|---|---:|---:|---:|:---:|
| accuracy        | 0.9573719042169093 | 0.9573719042169093 | 0.0e+00 | ✅ |
| precision_macro | 0.9357466806581893 | 0.9357466806581893 | 0.0e+00 | ✅ |
| recall_macro    | 0.9207280814301134 | 0.9207280814301134 | 0.0e+00 | ✅ |
| f1_macro        | 0.9251579583107636 | 0.9251579583107636 | 0.0e+00 | ✅ |
| n_samples       | 1454               | 1454               | 0       | ✅ |
| `config_hash`   | `57806a92`         | `57806a92`         | match   | ✅ |

## Result

**PASS — bit-exact reproduction across all four macro metrics.**

Every digit of every macro metric matches the locked value. The
`RunCache` (prep + STFT + CWT cached per `(path, use_denoise)`), the
fold-local discriminative-template construction, the `StandardScaler`
fit-on-train-only, the soft-voting ensemble with constant equal
weights, and `HistGradientBoostingClassifier(random_state=20260515)`
together produce a deterministic pipeline given the locked manifest
and split.

The audit does not modify the locked artefacts under
`outputs/metrics/dclde2011_candidate_summary.csv` or
`outputs/reports/expanded_result_lock.md`; the re-run lives entirely
under `outputs/expanded_repro_check/`.

The original Watkins-only lock at
`outputs/reports/final_result_lock.md` (mtime
`2026-05-17 06:14:12.665507400 -0400`) is **unchanged** by this pack.

## What this audit does NOT cover

- It does not validate the other two candidate runs
  (`baseline_mfcc_svm`, `primary_template_gbdt_discriminative`) on the
  candidate manifest. Those numbers (0.9087/0.8479 and 0.9408/0.8978)
  remain at their first-run T-531 values; spot-checking either uses
  the same reproduce pattern as above.
- It does not validate the DCLDE 2011 second-benchmark
  (`outputs/reports/dclde2011_eval_benchmark_report.md`).
- It does not validate cross-machine reproducibility — only this
  Windows + Python 3.14.4 + numpy/scipy install. A different OS or
  BLAS could shift the last few digits without invalidating the
  result (the ±0.001 tolerance would still pass).

## Command used for the audit re-run

```powershell
python `
  scripts\run_experiment.py `
  --manifest data\manifest_dclde2011_candidates.yaml `
  --splits data\splits\seed_20260515_dclde2011_candidates.csv `
  --runs primary_template_gbdt_ensemble_equal `
  --folds 5 --max-per-class 500 `
  --summary-csv-name expanded_repro_check_summary.csv `
  --per-class-csv-name expanded_repro_check_per_class.csv `
  --outputs-root outputs\expanded_repro_check `
  --no-template-figs
```
