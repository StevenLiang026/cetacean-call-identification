# Data expansion report (2026-05-17)

> **Correction (October 2026, publication pass).** The "locked classical baseline" 0.8135 below comes from
> an earlier run capped at 80 clips per class (530 recordings). On the 565 recordings used elsewhere the
> baseline is 0.8233. See the top-level README, section 3.

> **Correction (December 2026).** "Byte-identical" in the table below means a match by the decimated-waveform
> fingerprint of `scripts/expand_inventory.py` (64 samples rounded to 1e-3, sample count, energy bucket) for all
> 200 Internet Archive files; bytes were not compared.

## TL;DR

**No new data was added.** All accessible sources either had no new recordings
relative to the HF mirror or did not cover the bottleneck classes.
Therefore the locked 565-recording results (Night 3 champion 0.8766,
sprint best 0.9037) **remain canonical and unchanged**. The data-expansion
pack's manifest / splits / experiment-rerun stages were no-ops and were
not executed; their outputs would have been identical to the pre-existing
artefacts.

## Sources audited

| Source | Status | Outcome for the 8 selected classes |
|---|---|---|
| Hugging Face mirror `confit/wmms-parquet` | Already FULLY local (1697/1697 rows, 4/4 parquet shards as of 2026-05-16) | No new files remote; **0 additional recordings** |
| WHOI official `cis.whoi.edu/.../whalesounds/` | Still under maintenance (`https://maintenance.whoi.edu/`), re-checked 2026-05-17 08:30 | Inaccessible; **0 additional recordings** |
| WHOI alternate `whoicf2.whoi.edu/.../whalesounds/` | Same maintenance redirect | Inaccessible; **0 additional recordings** |
| Internet Archive Best-Of `archive.org/details/watkins_best_of_whales_202008` | Live; downloaded the 3 per-species ZIPs that match our targets (`long_finned_pilot_whale.zip`, `short_finned_pilot_whale.zip`, `melon_headed_whale.zip`) | After waveform-hash dedup against HF: **0 unique recordings** (all 200 IA files are byte-identical to HF; both come from the same Watkins Best-Of subset) |
| Internet Archive Full Cuts | Explicitly forbidden by the pack (too large, no per-species browsing) | Not attempted |
| IA `watkins_best_of_whales.zip` (the 616 MB consolidated archive) | Sum of per-species ZIPs is 635 MB; the consolidated is smaller (compression dictionary reuse) → no extra species | Not attempted |

## Why this is unsurprising

The HF parquet mirror `confit/wmms-parquet` was itself sourced from the
Watkins Best-Of collection (cited in its dataset card). The IA Best-Of
ZIPs ship the same Best-Of audio with a different packaging. **Both
routes draw from the same primary source**, so deduplication by waveform
hash naturally produces zero new recordings.

The other route — WHOI official — would have given us the *All-Cuts*
collection, which is broader than Best-Of and would have lifted per-class
counts substantially. WHOI is still unavailable.

## Per-class counts (no change)

| class_id | recordings (locked) | source |
|---|---:|---|
| spinner_dolphin | 114 | HF mirror |
| striped_dolphin | 81 | HF mirror |
| long_finned_pilot_whale | 70 | HF mirror (also in IA, dedup'd) |
| short_finned_pilot_whale | 67 | HF mirror (also in IA, dedup'd) |
| clymene_dolphin | 63 | HF mirror |
| melon_headed_whale | 63 | HF mirror (also in IA, dedup'd) |
| white_sided_dolphin | 55 | HF mirror |
| common_dolphin | 52 | HF mirror |
| **total** | **565** | — |

Full dedup decisions are in
`outputs/reports/data_expansion_inventory.md` and
`outputs/metrics/data_expansion_class_counts.csv`.

## Acceptance check

Per pack's Stage 6 rule: a new candidate champion is accepted only when
the expanded-data best clears **accuracy ≥ 0.93 AND macro F1 ≥ 0.90**.
Because no new data exists, there is no expanded-data result to evaluate.
Therefore:

- `outputs/reports/final_result_lock.md` is **not** overwritten.
- No `expanded_result_lock.md` is created.
- No `docs/decisions.md::D-019` entry is recorded (would have no evidence).
- The locked 565-recording results stand as the project's only audited
  numbers.

## Hardest-to-expand classes (the actual bottleneck)

The bottleneck for ≥0.93 is the small classes — `white_sided_dolphin`
(n=55), `common_dolphin` (n=52), `clymene_dolphin` (n=63) — but **none
of them appear in IA Best-Of**. The 3 IA-covered species
(long/short pilot whales and melon-headed whale) were already
near-saturated (67–70 each) in the HF mirror, so even if IA *had*
yielded new audio there, the residual confusion pool
(`outputs/reports/accuracy_gap_analysis.md`) would not have shrunk much.

## Remaining routes (not actionable in this pack)

1. **WHOI recovery**. The only true new-data route is WHOI All-Cuts. We
   will re-probe weekly. The acquisition policy and credit-line text are
   already documented in `docs/data.md`.
2. **New Bedford Whaling Museum**. Listed as the official second
   curator. Direct contact is the next escalation. The current pack does
   not authorise human credentials, so this is recorded as future work.
3. **CNN exploration**. See `outputs/reports/cnn_probe_report.md`
   (Stage 7 of this pack).

## Locked results — unchanged

| Result | Run id | Acc | F1 | Reference |
|---|---|---:|---:|---|
| Canonical (LOCKED) | `primary_template_gbdt_discriminative` | 0.8766 | 0.8624 | `outputs/reports/final_result_lock.md` |
| Best legal sprint | `primary_template_gbdt_ensemble_equal` | 0.9037 | 0.8919 | `outputs/reports/accuracy_sprint_report.md` |
| Locked classical baseline | `baseline_mfcc_svm` | 0.8135 | 0.8038 | `outputs/reports/final_result_lock.md` |
| Pre-expansion archive | — | — | — | `outputs/archive/pre_data_expansion_20260517/` |

No part of `outputs/metrics/` or `outputs/reports/` that supports these
numbers was modified by this pack.
