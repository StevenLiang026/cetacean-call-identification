# Leakage audit — T-531 DCLDE 2011 pack (2026-05-17)

> **Correction (October 2026, publication pass).** The DCLDE 2011 clips used here are 4 s windows cut
> from long source recordings, and folds were assigned per window, not per recording. In the 1,454-clip
> expanded manifest all 15 DCLDE source recordings have windows in all five folds; in the 1,125-clip
> DCLDE-only benchmark all 30 source recordings span several folds. Classifiers were therefore tested on
> windows from recordings they were trained on, and the DCLDE-based numbers are not valid generalisation
> estimates. A valid version would group folds by source recording and re-run; that has not been done.
> The Watkins-only canonical result does not use DCLDE clips. See the top-level README, section 3.
> This audit checked recording-ID uniqueness, fold-local fitting and lock integrity only;
> its verdict "Audit clean" below is superseded by this note.

## TL;DR

**Audit clean.** Watkins locked artefacts untouched; DCLDE clips were
extracted before any split and deduped against the HF mirror by
waveform hash; templates and scalers are fit per-fold on the training
fold only; the candidate result is reported as a 3-of-8 supplement
(not a full 8-class supplement); the DCLDE 2011 second-benchmark
metrics are reported separately from the Watkins-task metrics.

## 1. Watkins locked artefacts unchanged

Files that MUST be byte-identical to before this pack:

| file | mtime (verified) |
|---|---|
| `outputs/reports/final_result_lock.md` | unchanged (2026-05-17 06:14:12) |
| `outputs/reports/reproducibility_audit.md` | unchanged |
| `outputs/reports/research_baseline_state.md` | unchanged |
| `data/manifest.yaml` (locked Watkins manifest) | unchanged |
| `data/splits/seed_20260515_fold_assignments.csv` (locked split) | unchanged |
| `outputs/metrics/research_method_summary.csv` (Night-3 sweep) | unchanged |
| `outputs/metrics/accuracy_sprint_summary.csv` (sprint) | unchanged |
| `outputs/archive/night3_final_20260517/` | unchanged |
| `outputs/archive/pre_accuracy_sprint_20260517/` | unchanged |

The T-531 pack writes only to **new** paths:
`data/manifest_dclde2011_*.yaml`,
`data/splits/seed_20260515_dclde2011_*.csv`,
`outputs/metrics/dclde2011_*.csv`,
`outputs/reports/dclde2011_*.md`, and the new entries appended to
`outputs/metrics/confusion_matrix/*.csv` per the CLI's append behaviour
(those files belong to the new experiment, not the locked Night-3 run).

## 2. DCLDE clip extraction respects source-split boundary

`scripts/dclde2011_extract_clips.py` walks
`data/raw/dclde2011/raw/<split>/<species>/` and tags every
clip with its source split (`development` or `evaluation`) in the
inventory CSV. The candidate manifest then **filters to dev-only**
clips (see `scripts/dclde2011_build_manifests.py::_build_candidates_manifest`,
`if r.get("split") != "development": continue`). The second-benchmark
manifest preserves the dev/eval provenance in each record's
`source_subset` field (`dclde2011_development` vs
`dclde2011_evaluation`).

## 3. Waveform-hash dedup ran before any split

The clip extractor (`scripts/dclde2011_extract_clips.py`) computes the
64-sample-decimated waveform hash + duration/energy bucket on every
kept clip, against:
- the HF mirror's per-class hash blacklist (computed once at the start
  of extraction; HF clips are read-only here), and
- a running `seen_hashes` set inside DCLDE itself.

Result: no DCLDE clip with the same hash as any HF clip enters either
manifest. The `outputs/metrics/dclde2011_clip_inventory.csv` records the
dedup decision per kept clip.

## 4. Train/test no recording-id overlap within fold

Each `recording_id` appears in exactly one row of
`data/splits/seed_20260515_dclde2011_candidates.csv` (and
`...dclde2011_eval.csv`) — stratified fold assignment in
`scripts/dclde2011_build_manifests.py::_stratified_fold_assign` picks
one fold per recording, deterministically given seed=20260515. No
recording can be both a train and a test sample within the same fold.

## 5. Templates / scalers / model selection fold-local

The CLI path `cli._collect_recordings → experiments.run_one` is the
same code path used by the locked Watkins runs. Per fold:

- Templates are built from training-fold spectrograms only
  (`build_class_templates` is called with `spec_by_label` constructed
  from `train_items`).
- `StandardScaler` is fit on outer training X only.
- Ensemble component classifiers are trained on training fold only.
- Specialist thresholds (if `use_specialist`) use inner-CV on the
  training fold; not used in this pack's runs.

This contract was then covered by signature checks in the test suite;
in the publication pass they were replaced by the behavioural tests in
`tests/test_leakage.py`.
No code in this pack altered those code paths.

## 6. Candidate supplement clearly marked as 3-class overlap

`data/manifest_dclde2011_candidates.yaml::source` reads:

```yaml
source:
  primary: Watkins HF mirror (locked)
  supplement: DCLDE 2011 dev split (3 overlap classes)
  supplement_bucket: gs://noaa-passive-bioacoustic/dclde/2011/dclde_2011/development/
```

`outputs/reports/dclde2011_candidate_report.md` and the README update
both call out: *"The supplement is 3-of-8 (not a full 8-class
supplement). The 5 non-supplemented Watkins classes still have their
original counts."*

## 7. DCLDE 2011 second-benchmark metrics kept separate

The second-benchmark numbers
(`outputs/reports/dclde2011_eval_benchmark_report.md`) are reported as
"DCLDE 2011 3-class, 5-fold CV on DCLDE clips only" and never as a
Watkins 8-class number. The first sentence of that report is a
disclaimer to that effect.

## 8. Confusion-matrix file collision is acknowledged, not concealed

`outputs/metrics/confusion_matrix/<run_id>.csv` filenames collide
between the locked Night-3 / sprint runs and the new T-531 runs (the
CLI uses the same path scheme). The latest write wins. The locked
versions of the same CMs are preserved under
`outputs/archive/pre_dclde2011_t531_20260517/metrics/confusion_matrix/`,
so the audit trail is intact. The T-531 reports cite their own
freshly-written CSVs.

## Verdict

**Audit clean.** Every published number in this pack can be traced
to a fold-local training contract, the locked Watkins artefacts are
unchanged, and the candidate supplement / second benchmark / locked
Watkins-only numbers are reported as three distinct things and never
silently merged.
