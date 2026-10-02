# `configs/` — locked-experiment recipes

This directory contains **one YAML per locked experiment**. Each
config is a declarative recipe that ties together a manifest, a
split, a run id, the expected macro metrics, the lock file that
records them, and the caveats that must be quoted alongside the
metrics. The package CLI (`python -m cetacean_call_id`) reads exactly
one config at a time so every command's behaviour is determined by
that file.

## Files

- `watkins_only_locked.yaml` — the **canonical result**.
  Locked at `outputs/reports/final_result_lock.md` on
  2026-05-17 06:13. `primary_template_gbdt_discriminative` on the
  Watkins HF 565-recording manifest. Macro accuracy **0.8766**,
  macro F1 **0.8624**.

- `expanded_dclde_locked.yaml` — the **expanded candidate** result
  with DCLDE 2011 supplement for 3 of 8 classes. Locked at
  `outputs/reports/expanded_result_lock.md` on 2026-05-17 19:12.
  `primary_template_gbdt_ensemble_equal` on the 1454-recording
  Watkins+DCLDE manifest. Macro accuracy **0.9574**, macro F1
  **0.9252**. **Not a performance estimate**: windows cut from the same
  DCLDE source recording fall in both training and test folds
  (recording-level leakage; see the top-level README, section 3).

## Schema (each YAML carries)

| key | purpose |
|---|---|
| `result_name` | human-readable label |
| `benchmark_type` | `watkins_only_canonical` or `expanded_watkins_dclde` |
| `manifest`, `splits`, `run_id`, `seed`, `folds`, `max_per_class` | reproducible run recipe |
| `expected_metrics`, `expected_metrics_full_precision`, `tolerance` | what `reproduce` compares against |
| `config_hash_expected`, `n_samples_expected` | recipe hash, printed by `report` and not checked; record count, checked by `audit` |
| `lock_file`, `lock_file_size_bytes`, `lock_file_sha256` | lock file the audit must guard (`lock_file_mtime` is kept for the record; the hash is what is checked) |
| `output_subtree` | where `reproduce` writes (kept separate from locked metrics) |
| `dataset_caveat` | mandatory paragraph the `report` command prints |
| `required_source_summary` | data composition the reader must know |
| `forbidden_claims` | bullet list of claims that must never be made about this result |
| `audit_pointer` | path to the original bit-exact audit |

## Why two configs and not one combined run

The two locks describe **different manifests, different per-class
sample counts, and different benchmark stories**. Merging them would
hide which manifest the metric applies to. Each `forbidden_claims`
field calls this out explicitly so a reviewer who reads the configs
sees the constraint before running anything.

## How to use

```bash
# Health check (env + manifest + lock integrity)
python -m cetacean_call_id doctor --config configs/watkins_only_locked.yaml

# Print the locked numbers + caveats
python -m cetacean_call_id report --config configs/watkins_only_locked.yaml

# Verify the lock files haven't drifted
python -m cetacean_call_id audit --config configs/watkins_only_locked.yaml
python -m cetacean_call_id audit --config configs/expanded_dclde_locked.yaml

# Reproduce the locked numbers (full re-run, ~5-45 min depending on config)
python -m cetacean_call_id reproduce --config configs/watkins_only_locked.yaml

# Single-clip species prediction (DEMO ONLY — not an evaluation result)
python -m cetacean_call_id demo-predict --config configs/watkins_only_locked.yaml --audio path/to/clip.wav
```

Every command honours the `forbidden_claims` and the lock-guard;
nothing the CLI writes will overwrite either lock file.
