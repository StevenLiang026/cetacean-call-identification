# Architecture

> **Development record (May 2026), annotated in the October 2026 publication pass.** Where this file and the
> top-level README differ, the README is correct. In particular: the DCLDE 2011 results described here are not
> valid generalisation estimates, because clips cut from one source recording fall in several folds (README,
> section 3); the fold file was drawn uniformly at random per recording, not stratified by species; gains quoted
> against a baseline of 0.8135 use an earlier 530-recording run, while the 565-recording baseline is 0.8233;
> lock checks use SHA-256 rather than modification time; audio may live in the git-ignored `data/raw/` inside
> the repository, and a manifest's `local_root` may be repository-relative.

> **Status:** Defense-ready route accepted 2026-05-15. The primary pipeline (per the proposal) is locked in, alongside a classical baseline for comparison. Sub-parameters (STFT window length, CWT mother wavelet, template library size, GBDT impl, CV-k) are still open and will be set during Phase 2–5 (see `docs/decisions.md::D-010`).

## Defense-ready pipeline

### Primary path (Night 3 research-grade revision, 2026-05-17)

```
recordings
   │
   ▼
denoise            OFF by default for this Watkins delphinid benchmark
                   (Night 2 + Night 3 evidence: spectral subtraction
                    removes too much short-whistle energy; see
                    `docs/decisions.md::D-014` and `research_method_optimization.md`).
                   light_denoise stays available as a toggle for noisier
                   field recordings.
   │
   ▼
time-frequency     STFT (nperseg=512, noverlap=256, fixed resolution)
analysis           CWT  (cmor1.5-1.0, 32 log-spaced scales 2..64;
                   frequency-adaptive)
   │
   ▼
template           enhanced spectrograms × per-class library of K
matching           templates, selected **fold-locally** (training-set only)
                   via a deterministic **discriminative** procedure:
                       score(t) = intra_sim_to_class_center
                                  - max_inter_sim_to_other_class_centers
                                  + diversity_weight * (- max sim to chosen)
                   Greedy top-K by score; deterministic tie-break.
                   K = best-of `template_k_sweep.csv` (typically K=3..7).
                   → per-template similarity + per-class max/mean
                     + top1-top2 margin + summary statistics
                     + (optional) aligned 2-D shift offsets
                       (time ∈ {-8,-4,0,4,8} bins, freq ∈ {-4,0,4} bins)
   │
   ▼
feature vector     classical block (fused or not, per sweep)
                   ⊕ STFT template-match block
                   ⊕ CWT  template-match block
                   ⊕ (optional) aligned 2-D offset block
                   → standardised, finite, dtype=float32
   │
   ▼
HGBDT classifier   sklearn HistGradientBoostingClassifier
                   (max_iter=200, learning_rate=0.08, random_state=20260515)
                   → species class
```

Caching layer (Night 3 speed work): the experiment driver maintains a
`RunCache` keyed by `(path, use_denoise)` for prep / STFT / CWT spectrograms
so runs that share a denoise setting reuse all heavy work across folds.
This is what cut a single 5-fold run from ~45 min to ~2-5 min and made the
full sweep feasible inside the 8-hour pack.

### Program productization layer (2026-05-17 20:30, T-540)

The research code is wrapped by a small productized CLI in
`src/cetacean_call_id/cli_commands.py`, dispatched by
`src/cetacean_call_id/__main__.py` so the user can invoke
`python -m cetacean_call_id <command> --config <yaml>`. Subcommands:

| Subcommand | Purpose |
|---|---|
| `list-configs` | enumerate every YAML in `configs/` with one-line metric + lock-file summary |
| `doctor` | environment + manifest + lock-file integrity (15 checks) |
| `report` | print locked metrics + mandatory caveats + forbidden claims |
| `audit` | verify lock-file size+mtime **+ manifest/split parses + every split rid in manifest + no duplicate recording_id + split-vs-manifest class_id match + n_samples_expected match + sampled audio files exist** (8 checks) |
| `reproduce` | full re-run of the locked experiment, compare macros within tolerance |
| `demo-predict` | single-clip species prediction with the locked model (`--audio <wav>` or `--sample-from-manifest [--sample-class <cid>] [--sample-seed N]`); DEMO label |

Configuration lives in `configs/`:

- `configs/watkins_only_locked.yaml` — Watkins-only canonical result
  (`primary_template_gbdt_discriminative` = 0.8766 / 0.8624).
- `configs/expanded_dclde_locked.yaml` — Expanded Watkins+DCLDE
  candidate (`primary_template_gbdt_ensemble_equal` = 0.9574 / 0.9252).

Each YAML carries the manifest, split, run id, expected macro metrics
with full precision, the tolerance, the lock file size + mtime
baseline, the dataset caveat, and the forbidden-claims list. The
`audit` command compares the lock file on disk against the size+mtime
baseline; the `doctor` command runs the audit as one of its 15 checks
on top of environment and manifest verification.

A small `lock_guard` module (`src/cetacean_call_id/lock_guard.py`)
refuses to write to either lock file from any CLI subcommand. The
test suite exercises both the lock-guard refusal path and the
"drifted lock baseline" failure path
(`tests/test_cli.py::test_cmd_audit_fails_on_drifted_baseline`,
`test_forbid_writes_to_locks_raises`).

The original research CLI (`src/cetacean_call_id/cli.py` and
`scripts/run_experiment.py`) is preserved unchanged so the existing
experiment recipes (Night 1/2/3, accuracy sprint, DCLDE 2011) still
reproduce bit-exact.

### Accuracy-sprint extensions (2026-05-17, evidence kept but locked champion unchanged)

The 0.93 accuracy sprint added the following components to the codebase
as opt-in `RunConfig` toggles. They are *available* but the locked
canonical model (`primary_template_gbdt_discriminative`) does not use them.

- **`use_strong_features`** → 64-scalar acoustic descriptor
  (`features.stronger_acoustic_features`): whistle-contour stats (12),
  extended band-energy ratios (9), temporal-modulation envelope stats (8),
  MFCC Δ/ΔΔ summary (4), spectral summary (5), MFCC mean+std (26).
- **`use_specialist`** → fold-local pairwise / group specialists in
  `src/cetacean_call_id/specialists.py`. Six confusion groups
  (`stenella_triangle`, `globicephala_pair`, `common_vs_striped`,
  `long_vs_melon`, `white_vs_clymene`, `white_vs_spinner`).
  Margin threshold selected by inner 3-fold CV on the training fold.
- **`ensemble_components` + `ensemble_mode`** → soft-voting ensemble of
  `(template_hgbdt, fused_hgbdt, mfcc_svm, extratrees)`. Weights are
  either equal or tuned by an inner-CV grid search; **the outer test
  fold is never touched** during weight selection.
- **`augment_n_extra`** → train-only augmentation in
  `audio.make_train_augmentations` (time-shift + amplitude scaling +
  Gaussian noise at controlled SNR). Test fold is untouched.

The best-legal sprint variant (`primary_template_gbdt_ensemble_equal`,
4-component equal-weight soft vote) reached **0.9037 macro accuracy /
0.8919 macro F1** — a +2.7 pt gain over the locked champion but short of
the sprint's 0.93 / 0.90 acceptance targets. Per
`docs/decisions.md::D-018`, the locked champion remains canonical and
the ensemble is preserved as a documented best-legal candidate for
future iteration once additional data is available.

### Baseline path (defense comparison)

```
recordings
   │
   ▼
denoise (same module as primary; toggleable for ablation)
   │
   ▼
classical features   handcrafted / MFCC-style:
                     MFCCs, spectral centroid, bandwidth, rolloff,
                     zero-crossing rate, RMS energy
   │
   ▼
classical classifier  SVM (RBF) or Random Forest (choice deferred to Phase 5)
                      → species class
```

The baseline shares the dataset, the train/test split, the seed, and the denoising stage with the primary path so that the comparison isolates the **feature pipeline** (template-matching vs handcrafted) and the **classifier** (GBDT vs classical).

### Evaluation / reporting outputs

For both paths and every ablation run. Paths are **reserved** by `docs/data.md::Phase 2 Manifest and Artifact Contract`; the **experiment matrix** (which runs produce which artifacts, the canonical `run_id` catalog, and the required defense figures/tables F1..F8) lives in `docs/experiments.md`. The directories themselves are not yet created.

- **k-fold cross-validation** (k default = 5; stratified by species). Fold assignments: `data/splits/seed_20260515_fold_assignments.csv` (columns: `recording_id, class_id, fold, split, source_subset`).
- **Summary metrics** (macro + per-fold accuracy / precision / recall / F1): `outputs/metrics/summary_metrics.csv`.
- **Per-class metrics** (precision / recall / F1 per `class_id`): `outputs/metrics/per_class_metrics.csv`.
- **Confusion matrix:** numeric at `outputs/metrics/confusion_matrix.csv`; figure at `outputs/figures/confusion_matrix.png` (matches the CSV).
- **Spectrogram examples** (≥1 per class, with/without denoising overlay): directory `outputs/figures/example_spectrograms/`.
- **Template-match examples** (≥2 representative, template vs match position on spectrogram): directory `outputs/figures/template_matches/`.
- **Run summary report** (markdown, links to all of the above; defense-report appendix): `outputs/reports/run_summary.md`.
- **Run manifest** (dataset version, config hash, seed, environment snapshot) embedded at the top of the run summary for reproducibility.

## Proposed modules

| Module | Responsibility | Role | Status |
|---|---|---|---|
| `data/` | Resolve Watkins recordings via local manifest (audio not in repo); build deterministic species-stratified splits. | Both paths | TBD |
| `denoise/` | Stationary (ocean-noise model + normalization) + non-stationary (spectral subtraction / Wiener with online estimation). Toggleable for ablation. | Both paths | TBD |
| `tf_analysis/` | STFT with per-signal-type window + CWT for frequency-adaptive resolution. | Primary | TBD |
| `spectrogram_enhance/` | TF processing, outlier removal, contrast enhancement. | Primary | TBD |
| `template_match/` (`src/cetacean_call_id/templates.py`) | Build a fold-local library of K templates per class via deterministic greedy selection; compute per-template + per-class aggregate similarity features and a top1-top2 margin. | Primary | Implemented (Night 2 rescue, 2026-05-16) |
| `features/` (`src/cetacean_call_id/features.py`) | STFT, CWT, MFCC, and spectral summary; classical feature concatenation. | Both paths | Implemented |
| `baseline_features/` | MFCC + spectral statistics (centroid, bandwidth, rolloff, ZCR, RMS). | Baseline | TBD |
| `classifier/` | GBDT for primary; SVM/RF for baseline. Both expose the same fit/predict interface so evaluation can drive either. | Both paths | TBD |
| `evaluation/` | k-fold CV; per-class + macro metrics; confusion matrix; figure generation. | Both paths | TBD |
| `experiments/` | Driver scripts for the planned ablations (with/without denoise, STFT vs CWT, template features vs MFCC, baseline vs primary). | Both paths | TBD |

## Data flow

1. Recordings are resolved via a manifest pointing at the local Watkins copy outside the repo. Splits are deterministic given a seed and species-stratified.
2. Denoising (toggleable) handles stationary + non-stationary ocean noise.
3. **Primary path:** TF analysis → spectrogram enhancement → template matching → feature vector → GBDT → predictions.
4. **Baseline path:** classical-features extractor → classical classifier → predictions.
5. **Evaluation:** identical CV protocol for both paths; metrics, confusion matrix, and figures are emitted to a per-run output directory under `outputs/<exp_id>/`.

## External dependencies (Python; pinning deferred to Phase 2)

- `numpy`, `scipy`, `soundfile`, `librosa`, `pywavelets`
- `scikit-learn` (SVM / RF baseline; metrics; k-fold)
- `xgboost` or `lightgbm` (GBDT)
- `matplotlib` (figures), `pandas` (manifests, results tables)
- `pyyaml` (configs)

## Boundaries

- The project does **not** own dataset acquisition. Watkins is referenced via local manifest; no raw audio is committed.
- The project does **not** expose a service interface; it is research/experiment code.
- The project does **not** share code with other projects.
- **Pre-existing team artifacts** (MATLAB contour-extraction + simple decision-tree image-recognition framework) are **reference only** — they may inform feature design, but the Python implementation must not block on locating them (`decisions.md::D-008`).
- **Closed-set** classification only; open-set is out of scope and is treated as a documented limitation.
- **CNN is not primary**; mentioned only in the defense report's "Future Work" section.

## Open architectural questions (parameter-tuning; non-blocking for the route decision)

- **Q-A1.** STFT window length(s) per signal type (clicks vs whistles vs broadband social calls) — set in Phase 3.
- **Q-A2.** CWT mother wavelet (Morlet / complex Morlet / Mexican hat) and scale grid — set in Phase 3.
- **Q-A3.** Template library construction — **partially resolved (Night 2, 2026-05-16):** K=3 templates per class via deterministic greedy on the training fold (closest-to-class-mean + farthest-from-selected). Clustering-based / discriminative template learning remains open as a future-work follow-up.
- **Q-A4.** Feature-vector dimensionality — **resolved:** classical block (5 spectral stats + 13 MFCC means + 13 MFCC stds) plus, when `use_template=True`, per-template similarities + per-class max/mean + top1/top2 margin + summary stats per modality (STFT and optionally CWT). No PCA / feature selection layer applied; GBDT handles the dimensionality natively.
- **Q-A5.** GBDT implementation pick (scikit-learn `GradientBoostingClassifier`, XGBoost, or LightGBM) — set in Phase 4.
- **Q-A6.** Cross-validation k value (default 5) and stratification — finalized in Phase 5.

**Resolved:** Q-A7 (CNN-as-primary) → out of scope (`decisions.md::D-007`). Q-A8 (hierarchical vs flat) → flat closed-set (`decisions.md::D-005`).
