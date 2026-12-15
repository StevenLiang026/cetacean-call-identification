# Experiment Matrix and Defense Figures

> **Development record (May 2026), annotated in the October 2026 publication pass.** Where this file and the
> top-level README differ, the README is correct. In particular: the DCLDE 2011 results described here are not
> valid generalisation estimates, because clips cut from one source recording fall in several folds (README,
> section 3); the fold file was drawn uniformly at random per recording, not stratified by species; gains quoted
> against a baseline of 0.8135 use an earlier 530-recording run, while the 565-recording baseline is 0.8233;
> lock checks use SHA-256 rather than modification time; audio may live in the git-ignored `data/raw/` inside
> the repository, and a manifest's `local_root` may be repository-relative.

> **Correction (December 2026).** Where this file calls the mirror "byte-identical" or "byte-exact" with the WHOI
> or Internet Archive copies, the wording is stronger than the check. Files were compared by the fingerprint of
> `_decimated_waveform_hash` in `scripts/expand_inventory.py` (64 decimated samples rounded to 1e-3, plus sample
> count and an energy bucket), for 8 sampled WHOI files and for the 200 Internet Archive files. All of them
> matched and the per-class counts are equal; bytes were not compared, and the other WHOI files were not
> fingerprinted.

> **Status:** Plan only. No experiments have run. Output artifact paths are reserved by `docs/data.md::Phase 2 Manifest and Artifact Contract`. This document defines *which* runs will populate those paths, *what* each run produces, and *which* figures and tables the defense report draws from.

## Run IDs

Every metrics row and run-specific figure filename uses a stable **`run_id`** string. The canonical catalog:

| `run_id` | Family | Defense role |
|---|---|---|
| `primary_template_gbdt`          | Primary method               | **Mandatory** |
| `baseline_mfcc_svm`              | Classical baseline           | Mandatory **(pick one)** with `baseline_mfcc_rf` after T-102 |
| `baseline_mfcc_rf`               | Classical baseline           | Mandatory **(pick one)** with `baseline_mfcc_svm` after T-102 |
| `ablation_no_denoise`            | Ablation — pipeline stage    | Mandatory **(pick ≥1)** among the three ablations |
| `ablation_stft_only`             | Ablation — TF representation | Mandatory **(pick ≥1)** among the three ablations |
| `ablation_no_template_features`  | Ablation — feature pipeline  | Mandatory **(pick ≥1)** among the three ablations |

**Mandatory floor:** 1 primary + 1 baseline + 1 ablation = **3 runs minimum** (satisfies `requirements.md::C-F5` and `C-F6`).
**Optional extras:** the unchosen baseline (`svm` vs `rf`) and the unchosen ablations may be added if time remains; they share the same artifact paths and just contribute extra rows to the metrics CSVs.

### Baseline selection rule

After T-102 reveals the local sample counts and class imbalance:

- If max-class:min-class ratio **≥ 3**, prefer **`baseline_mfcc_rf`** — Random Forest is more tolerant of class imbalance out of the box.
- If imbalance is mild (ratio **< 3**) and the curated benchmark stays in the 6–8 range, prefer **`baseline_mfcc_svm`** — RBF-SVM is the textbook acoustic baseline and yields the cleanest comparison story.

The chosen baseline is recorded in `docs/decisions.md` by `tasks/todo.md::T-102a` (decision-only pack).

### Ablation selection rule

Pick the ablation whose result is **most informative** for the defense story:

- `ablation_no_denoise` → directly tests whether the proposal's emphasis on denoising was warranted.
- `ablation_stft_only` → tests whether the CWT branch adds value over STFT alone.
- `ablation_no_template_features` → tests whether the template-matching feature design beats classical MFCCs *with the same classifier* (GBDT).

A single well-chosen ablation satisfies `requirements.md::C-F6`. Recorded in `docs/decisions.md` by `tasks/todo.md::T-102b`.

## Run specifications

Each row defines the **input/output contract** for one `run_id`. All runs share the same dataset, the same `data/splits/seed_20260515_fold_assignments.csv`, and the same evaluation protocol (k-fold CV; default k = 5; per-class + macro metrics; confusion matrix).

| `run_id` | Purpose | Input features | Classifier | Denoise? | STFT? | CWT? | Template match? | Rows in `summary_metrics.csv` |
|---|---|---|---|:---:|:---:|:---:|:---:|---|
| `primary_template_gbdt`         | Proposal pipeline; ground for the defense story. | Template-match similarity values + positions (from enhanced STFT + CWT spectrograms). | GBDT (scikit-learn / XGBoost / LightGBM; pick in T-403). | ✅ | ✅ | ✅ | ✅ | k rows (one per fold) + 1 `fold=macro` row |
| `baseline_mfcc_svm`             | Classical defense baseline; isolates the contribution of the proposal pipeline. | MFCCs + spectral centroid, bandwidth, rolloff, ZCR, RMS energy. | SVM (RBF kernel). | ✅ | ✅ | ❌ | ❌ | k + 1 macro row |
| `baseline_mfcc_rf`              | Alternative classical baseline; tolerates class imbalance better. | Same feature set as `baseline_mfcc_svm`. | Random Forest. | ✅ | ✅ | ❌ | ❌ | k + 1 macro row |
| `ablation_no_denoise`           | Tests the value of the denoising stage. | Same as `primary_template_gbdt`. | GBDT (same impl as primary). | ❌ | ✅ | ✅ | ✅ | k + 1 macro row |
| `ablation_stft_only`            | Tests the value of the CWT branch. | Template-match features computed from STFT-only spectrograms (no CWT). | GBDT (same as primary). | ✅ | ✅ | ❌ | ✅ | k + 1 macro row |
| `ablation_no_template_features` | Tests the value of the template-matching feature design (holds classifier = GBDT constant). | MFCC + spectral stats (same as classical baseline). | GBDT (same as primary). | ✅ | ✅ | ❌ | ❌ | k + 1 macro row |

### Cross-tabulation: what each comparison isolates

- `primary_template_gbdt` vs `baseline_mfcc_{svm|rf}` → **end-to-end proposal contribution** (features + classifier vs classical features + classical classifier).
- `primary_template_gbdt` vs `ablation_no_denoise` → **denoise** (everything else held constant).
- `primary_template_gbdt` vs `ablation_stft_only` → **CWT** contribution (STFT only vs STFT + CWT).
- `primary_template_gbdt` vs `ablation_no_template_features` → **template-matching feature design** (classifier held to GBDT).
- `baseline_mfcc_{svm|rf}` vs `ablation_no_template_features` → **classifier** alone (SVM/RF vs GBDT) on the same MFCC + spectral-stats features.

## Metrics

All metrics are computed **per fold**, then macro-averaged across folds. Every row in either CSV carries a `run_id` foreign key into the catalog above.

### `outputs/metrics/summary_metrics.csv` — one row per (run, fold)

| Column | Notes |
|---|---|
| `run_id`          | FK to the run catalog. |
| `fold`            | `0..k-1`, or `macro` for the across-folds aggregate row. |
| `accuracy`        | Overall accuracy. |
| `precision_macro` | Macro-averaged precision across classes. |
| `recall_macro`    | Macro-averaged recall. |
| `f1_macro`        | Macro-averaged F1. |
| `n_samples`       | Number of test samples in this fold (or sum, for the macro row). |
| `seed`            | RNG seed used for splits + classifier. |
| `config_hash`     | Hash of the YAML config used for this run. |
| `created_at`      | ISO-8601 timestamp. |

### `outputs/metrics/per_class_metrics.csv` — one row per (run, fold, class_id)

| Column | Notes |
|---|---|
| `run_id`   | FK. |
| `fold`     | As above. |
| `class_id` | FK to the manifest's `classes` list. |
| `precision`| Per-class precision. |
| `recall`   | Per-class recall. |
| `f1`       | Per-class F1. |
| `support`  | Number of test samples of this class in this fold. |

### Confusion matrix

Per-run numeric matrices are written to `outputs/metrics/confusion_matrix/<run_id>.csv` (rows = true class, columns = predicted class). The single canonical figure `outputs/figures/confusion_matrix.png` plots the primary run; the optional `confusion_matrix_comparison.png` overlays primary vs baseline vs chosen ablation.

## Defense figures and tables

These are **the** figures and tables the defense report and slide deck draw from. Each ties to one or more `run_id`s and a path under `outputs/`.

| # | Figure / table | Source data | Path | Used in defense narrative |
|---|---|---|---|---|
| F1 | **Class sample-count table** | Manifest `classes[].local_count` after T-102 | inline in `outputs/reports/run_summary.md` (CSV reserved at `outputs/metrics/class_sample_counts.csv`) | "What dataset / what 6–10 classes / why these" |
| F2 | **Example spectrograms per class** | one representative recording per class, with/without denoising overlay | `outputs/figures/example_spectrograms/<class_id>.png` | "What signals look like; why denoising matters" |
| F3 | **Pipeline diagram** | static figure; polished export of the `architecture.md` ASCII diagram | `outputs/figures/pipeline_diagram.png` (reserved) | "What the system does end-to-end" |
| F4 | **Primary vs baseline metrics table** | `summary_metrics.csv` rows where `fold=macro` for `primary_template_gbdt` + chosen baseline | inline table in `outputs/reports/run_summary.md` | "How the proposal compares to the classical approach" |
| F5 | **Ablation metrics table** | `summary_metrics.csv` rows for `primary_template_gbdt` + chosen ablation(s) | inline table in `outputs/reports/run_summary.md` | "Which pipeline component is doing the work" |
| F6 | **Per-class F1 bar chart** (primary vs baseline) | `per_class_metrics.csv` filtered to `fold=macro` | `outputs/figures/per_class_f1_bars.png` | "Where the model wins / loses across species" |
| F7 | **Confusion matrix** | `outputs/metrics/confusion_matrix/primary_template_gbdt.csv` | `outputs/figures/confusion_matrix.png` | "Which similar-species pairs get confused" |
| F8 | **Template-match visualization** | ≥2 representative template/match overlays from the primary run | `outputs/figures/template_matches/<class_id>_<idx>.png` | "How template matching works visually" |

Optional / nice-to-have (not required for defense):

- F9 — Confusion-matrix comparison panel (primary vs baseline vs chosen ablation) at `outputs/figures/confusion_matrix_comparison.png`.
- F10 — Spectrogram comparison panel (denoise on/off, same clip) at `outputs/figures/denoise_comparison.png`.

## Output path mapping (reused from T-201)

| Artifact | Path |
|---|---|
| Summary metrics                    | `outputs/metrics/summary_metrics.csv` |
| Per-class metrics                  | `outputs/metrics/per_class_metrics.csv` |
| Confusion matrix (numeric, per run)| `outputs/metrics/confusion_matrix/<run_id>.csv` |
| Confusion matrix (figure, primary) | `outputs/figures/confusion_matrix.png` |
| Spectrogram examples               | `outputs/figures/example_spectrograms/` |
| Template-match examples            | `outputs/figures/template_matches/` |
| Run summary report                 | `outputs/reports/run_summary.md` |

The contract is owned by `docs/data.md::Phase 2 Manifest and Artifact Contract`; this document links to it rather than redefining it.

## `run_id` conventions

- Every row in any metrics CSV **must** include `run_id`.
- Every figure filename **should** include `run_id` when the figure is run-specific (confusion matrix, per-run examples, ...). Multi-run comparison figures use `<comparison_name>.png` instead (e.g., `confusion_matrix_comparison.png`).
- `run_id` is also the foreign key that lets `outputs/reports/run_summary.md` table-join across `summary_metrics.csv`, `per_class_metrics.csv`, and per-run confusion-matrix CSVs.

## Status

- **First defense MVP executed 2026-05-15** during an overnight run. 3 runs × 5-fold CV on 251 recordings from 8 acoustically similar cetacean species (Watkins HF mirror, partial download).
- **Night 2 defense hardening executed 2026-05-16.** Full HF mirror local (1697/1697 rows = 100%); 565 recordings extracted; `templates.py` rescued with K=3 fold-local templates per class via deterministic greedy; 4 runs × 5-fold CV (`primary_template_gbdt`, `baseline_mfcc_svm`, `ablation_no_template_features`, `ablation_no_denoise`).
- **T-101b** (data acquisition) closed twice: partial via HF mirror fallback (Night 1) and full via Night 2 retry after HF rate-limit lifted.
- **T-102** (inventory + class confirmation) closed; all 8 provisional classes pass the ≥20 threshold with stronger margins (52–114 each on the full mirror).
- **T-102a / T-102b** (baseline + ablation picks) closed; see `docs/decisions.md::D-011` and `::D-012`.
- **T-502** (primary pipeline rescue) closed via the Night 2 multi-template implementation; see `docs/decisions.md::D-013`.

## Defense MVP results (Night 1, 2026-05-15)

5-fold cross-validation, stratified, seed=20260515, 251 total recordings across 8 acoustically similar cetacean species (partial HF mirror, ~47%), clip length 4.0 s @ 22050 Hz, light spectral-subtraction denoise, **single class-mean template per class**:

| run_id | accuracy | precision_macro | recall_macro | f1_macro |
|---|---:|---:|---:|---:|
| **baseline_mfcc_svm**             | **0.7376** | **0.7433** | **0.7480** | **0.7250** |
| ablation_no_template_features (MFCC + GBDT) | 0.7224 | 0.7091 | 0.6967 | 0.6823 |
| primary_template_gbdt             | 0.5203 | 0.5349 | 0.5298 | 0.4940 |

**Night 1 reading.** The classical baseline outperformed the proposal-grounded primary path by ~22 accuracy points. The ablation (MFCC features + GBDT classifier) sits between baseline and primary, almost matching the baseline — which means the **gap was driven by the feature pipeline (template-matching vs MFCC), not by the classifier choice (SVM vs GBDT)**. Night 1 artefacts archived at `outputs/archive/night1_20260515/`.

## Expanded result lock (T-535, 2026-05-17 19:12)

The T-531 candidate result was frozen on 2026-05-17 19:12 in
`outputs/reports/expanded_result_lock.md` after a bit-exact
reproducibility audit (`outputs/reports/expanded_reproducibility_audit.md`).

| Field | Value |
|---|---|
| `run_id` | `primary_template_gbdt_ensemble_equal` |
| `config_hash` | `57806a92` |
| Manifest | `data/manifest_dclde2011_candidates.yaml` (1454 records) |
| Split | `data/splits/seed_20260515_dclde2011_candidates.csv` |
| Accuracy (macro) | **0.9574** |
| Macro F1 | **0.9252** |
| Reproducibility audit | **PASS bit-exact** (Δ = 0.0 across all 4 macro metrics) |
| Original Watkins-only lock | preserved unchanged (mtime 2026-05-17 06:14:12) |

The expanded lock is a **parallel** record alongside the Watkins-only
lock at `outputs/reports/final_result_lock.md`. The two are not
interchangeable: the Watkins-only number is the thesis citation; the
expanded number is the candidate-champion citation with the documented
3-of-8 supplement caveat.

## DCLDE 2011 supplement (T-531, 2026-05-17 — target cleared on candidate manifest)

Implementation of the recommendation from the feasibility pack.
Downloaded 5.08 GB of DCLDE 2011 dev+eval for the 3 overlap species,
extracted 889 dev + 236 eval clips, and ran the locked models on two
new manifests (Watkins+DCLDE candidates, DCLDE-only second benchmark).

### Candidate manifest (Watkins 565 + DCLDE dev 889 = 1454)

5-fold species-stratified CV, seed 20260515. **Target 0.93 / 0.90 cleared.**

| run_id | accuracy | macro F1 | n |
|---|---:|---:|---:|
| **`primary_template_gbdt_ensemble_equal`** | **0.9574** | **0.9252** | 1454 |
| `primary_template_gbdt_discriminative` | 0.9408 | 0.8978 | 1454 |
| `baseline_mfcc_svm` | 0.9087 | 0.8479 | 1454 |

All 8 classes ≥ 0.87 F1; the 3 DCLDE-supplemented classes (spinner,
common, melon-headed) all > 0.96. Even the 5 non-supplemented Watkins
classes lifted (white-sided 0.92, long-finned 0.91, striped 0.90), a
side effect of the richer cross-class template library. Caveat: this
is a **3-of-8 supplement**, not a full 8-class data expansion.

### DCLDE 2011 second benchmark (1125 DCLDE-only clips, 3 classes)

| run_id | accuracy | macro F1 | n |
|---|---:|---:|---:|
| `primary_template_gbdt_ensemble_equal` | 0.9938 | 0.9937 | 1125 |
| `baseline_mfcc_svm` | 0.9769 | 0.9765 | 1125 |

3-class so the absolute numbers are not comparable to the Watkins
8-class result. Headline: the ensemble's ~+1.7-pt margin over the
baseline reproduces on a different dataset → method generalises.

Reports / artefacts:
`outputs/reports/dclde2011_download_report.md`,
`dclde2011_clip_extraction.md`,
`dclde2011_candidate_report.md`,
`dclde2011_eval_benchmark_report.md`,
`leakage_audit_dclde2011_t531.md`. CSVs:
`outputs/metrics/dclde2011_candidate_summary.csv`,
`dclde2011_eval_summary.csv`,
`dclde2011_clip_inventory.csv`,
`dclde2011_remote_files.csv`.

## Alternative dataset feasibility (2026-05-17 10:23 — investigation pack)

A read-first investigation pack probed candidate external bioacoustic
datasets (DCLDE 2011 / 2013 / 2015 / 2018 / 2022 / 2027, NOAA NCEI PAD
archive, SanctSound, Orcasound, MobySound, Hugging Face `cetacean`
search). No large audio was downloaded; only small metadata/README/JSON
files were pulled.

**Top recommendation**: DCLDE 2011 Annotated Odontocete Whistles —
3 of our 8 target classes overlap (spinner, common, melon-headed) with
per-file species labels and per-whistle contour boundaries. Annotated
subset is ~5–20 GB (vs DCLDE 2022's 4 TB), making it the only candidate
actionable in a scoped follow-up pack. The eval split also adds 4
extra species, suitable as a second benchmark for "method generalises
beyond Watkins".

**Honest caveat**: the bottleneck class `white_sided_dolphin` (n=55) has
no overlap with any probed dataset, so clearing 0.93 macro accuracy
still requires WHOI master tapes (currently unavailable) or a separate
manually-annotated source.

Full reports:
`outputs/reports/alternative_dataset_goal.md`,
`alternative_dataset_feasibility.md`,
`dclde2011_probe.md`, `dclde2022_probe.md`,
`other_datasets_probe.md`,
`alternative_dataset_recommendation.md`.
Feasibility CSV: `outputs/metrics/alternative_dataset_feasibility.csv`.

## Data expansion attempt (2026-05-17 08:26 — no-op)

The accuracy-sprint best (0.9037) missed the 0.93 target; the natural
next step was more recordings per class. The data-expansion pack
verified:

- HF mirror is already fully local (1697/1697 rows; no new shards remote).
- WHOI official + alternate hosts still on the maintenance redirect.
- IA Best-Of mirror covers only 3 of our 8 target classes
  (long_finned / short_finned pilot whales + melon-headed whale); for
  those 3, every IA recording deduplicated against the HF mirror by
  waveform hash (200/200 byte-identical), so **0 new recordings were
  added**.

Reports:
`outputs/reports/data_expansion_report.md`,
`outputs/reports/data_expansion_inventory.md`,
`outputs/reports/leakage_audit_data_expansion.md`.

### Neural-network probe (MLP fallback)

PyTorch was not in the venv at that point, so the "CNN probe" stage
ran an `MLPClassifier` on
the locked champion's feature set (`discriminative templates + strong
acoustic features`). Three sizes were tried (`mlp_small` 64;
`mlp_medium` 128/64; `mlp_wide` 256/128), each with early-stopping on
an inner 15% of the training fold. Best variant (`mlp_wide`) reached
**0.8510 macro accuracy / 0.8403 macro F1** — **below** the locked
HistGradientBoosting champion (0.8766) on the same features. The MLP
probe therefore confirms that on this 565-recording 8-class benchmark a
small fully-connected neural network does not unlock additional accuracy
relative to GBDT; a true CNN learning features from scratch is the only
remaining algorithmic lever. Full table:
`outputs/reports/cnn_probe_report.md`.

> **Correction (December 2026).** The macro F1 of `mlp_wide` is 0.8346, not 0.8403
> (`outputs/metrics/cnn_probe_summary.csv`). The probe's features are those of `primary_template_gbdt_strong`
> (templates plus the 64-feature acoustic block), on which HistGradientBoosting reaches an accuracy of 0.8872
> (`outputs/metrics/accuracy_sprint_summary.csv`); the 0.8766 quoted above is the accuracy of the canonical
> model, which uses different features. Like for like, the MLP is 3.6 accuracy points below
> HistGradientBoosting.

## Accuracy sprint (2026-05-17, started 06:32)

The "0.93 accuracy" sprint pack tested whether adding stronger acoustic
features, pairwise specialists, soft-voting ensembles, training-fold
augmentation, and a few hyperparameter variants could push the proposal
pipeline past the locked-champion 0.8766 toward the 0.93 / 0.90 targets.

All sprint variants honour the locked split file
`data/splits/seed_20260515_fold_assignments.csv`, the locked baseline
definition, and the no-leakage contract; full audit at
`outputs/reports/leakage_audit_accuracy_sprint.md`.

Detailed result tables and per-variant deltas live in
`outputs/reports/accuracy_sprint_report.md`; the comparison figure is
at `outputs/figures/accuracy_sprint_comparison.png`; the winner's
confusion matrix is at `outputs/figures/accuracy_sprint_confusion_matrix.png`.

### Sprint variants (run_id catalogue)

| run_id | Strong features | Specialists | Ensemble | Augmentation | Notes |
|---|:---:|:---:|---|:---:|---|
| `primary_template_gbdt_discriminative` (locked champion) | – | – | – | – | reference |
| `primary_template_gbdt_strong` | ✓ | – | – | – | adds 64-scalar acoustic block (whistle contour, band ratios, modulation, MFCC Δ/ΔΔ) |
| `primary_template_gbdt_specialist` | ✓ | ✓ (6 groups, fold-local) | – | – | inner-CV margin threshold per group |
| `primary_template_gbdt_ensemble_equal` | ✓ | – | equal-weight soft vote | – | components: template_hgbdt + fused_hgbdt + mfcc_svm(proba) + extratrees |
| `primary_template_gbdt_ensemble_tuned` | ✓ | – | inner-CV tuned weights | – | grid-searched weights on inner 3-fold |
| `primary_template_gbdt_augmented` | ✓ | – | – | ✓ (n_extra=2) | time-shift + amp-scale + noise on training fold only |
| `primary_template_gbdt_full_stack` | ✓ | ✓ | ✓ tuned | ✓ | combines all four levers |
| `baseline_mfcc_svm` (locked, re-run within sweep) | – | – | – | – | held fixed; see lock file |

## Final locked result (2026-05-17 06:13, frozen)

**Winner:** `primary_template_gbdt_discriminative` (`config_hash=fc30f1d6`).
**Locked numbers:** macro accuracy **0.8766**, macro F1 **0.8624**,
macro precision 0.8728, macro recall 0.8681 (5-fold species-stratified CV,
565 recordings, seed=20260515).

These numbers MUST NOT be edited after this date even if a future re-run
produces slightly different metrics. The lock contract lives at
`outputs/reports/final_result_lock.md`; a bit-exact reproducibility audit
is recorded at `outputs/reports/reproducibility_audit.md` (zero difference
across all four macro metrics).

Downstream thesis / defense materials drawn from this lock (not distributed with this repository):

- `outputs/reports/paper_experiment_section_zh.md` — full 中文 experiment chapter
  (data, preprocessing, methods, scoring formula, baseline, ablations,
  results, confusion, limitations).
- `outputs/reports/defense_slide_outline_zh.md` — 13-page PPT outline with
  per-slide title + core figure + talking points.
- `outputs/reports/defense_qa_zh.md` — 14 expected Q&A items with short +
  expanded answers.

## Night 3 results (2026-05-17, research-grade optimization)

The "time is enough" research pack opened on 2026-05-16 20:44 and ran a
six-variant core sweep + three follow-up sweeps (K, classifier, denoise).
Headline numbers and contribution analysis live in
`outputs/reports/research_method_optimization.md`; per-class winners and
the most-improved species are in `outputs/reports/error_analysis.md`; the
final picked model + reproducible command are in
`outputs/reports/final_model_selection.md`.

Key contributions exercised in the sweep:

- **Discriminative template selection.** Replaces the Night 2 "closest-to-mean
  + farthest-from-selected" greedy with a per-candidate score
  `intra_sim_to_class_center − max_inter_sim_to_other_class_centers
   + diversity_weight × diversity`. Templates stay fold-local;
  determinism is enforced by sort + first-match tie-break and verified
  by `tests/test_research.py::test_discriminative_deterministic_across_calls`.
- **Aligned matching.** 2-D shift search over `time ∈ {-8,-4,0,4,8}` bins and
  `freq ∈ {-4,0,4}` bins; the per-template feature vector then carries the
  best similarity, the chosen time offset, and the chosen freq offset.
- **Fused acoustic features.** A 48-scalar block that complements the
  template-match features: MFCC mean/std, delta-MFCC summary, spectral
  centroid/bandwidth/rolloff mean+std, ZCR, RMS, 6 band-energy ratios,
  peak-bin trajectory stats, frame-energy envelope stats.
- **HistGradientBoostingClassifier** replaces the Night 2
  GradientBoostingClassifier on the primary path for ~5× speedup with no
  measurable accuracy loss.

Speed work — a `RunCache` keyed by `(path, use_denoise)` for prep / STFT /
CWT spectrograms means each fold reuses spectrograms across runs that
share a denoise setting. This cut a Night 2 single primary run from ~45 min
to ~2-5 min and made the full sweep feasible inside the 8-hour budget.

The within-sweep baseline (`baseline_mfcc_svm` at `max-per-class=120`,
i.e. all 565 available recordings) is **0.8233 accuracy / 0.8067 macro F1**;
this is the fair within-sweep comparison fence. The originally-locked Night 2
baseline number (0.8135 / 0.8038 at `max-per-class=80`) stays in
`outputs/archive/pre_research_optimization_20260516/` and in
`outputs/reports/research_baseline_state.md`. The Night 2 champion
(`ablation_no_denoise` = 0.8482) is the harder reference: any research
contribution we claim must beat that, not just the locked 0.8135.

## Night 2 results (2026-05-16, defense hardening run)

5-fold cross-validation, stratified, seed=20260515, **565 total recordings** across the same 8 species (full HF mirror = 1697/1697 rows), clip length 4.0 s @ 22050 Hz, **multi-template fold-local feature extraction (K=3 templates per class via deterministic greedy)**:

| run_id | accuracy | precision_macro | recall_macro | f1_macro |
|---|---:|---:|---:|---:|
| **ablation_no_denoise**           | **0.8482** | **0.8546** | **0.8443** | **0.8379** |
| baseline_mfcc_svm                 | 0.8135 | 0.8187 | 0.8041 | 0.8038 |
| primary_template_gbdt             | 0.8083 | 0.8148 | 0.8054 | 0.7998 |
| ablation_no_template_features     | 0.7927 | 0.7967 | 0.7814 | 0.7831 |

**Night 2 reading.** Two big movements relative to Night 1:

1. **Primary closed the gap.** Primary went from 0.5203 → 0.8083 accuracy (+29 pts). Most of the gain comes from (a) ~2.25× more training data and (b) the multi-template fold-local features (per-template similarities + per-class max/mean + top1–top2 margin). The remaining primary-vs-baseline gap is now only ~0.5 pts and well within fold-to-fold variation; both methods are competitive on this benchmark.
2. **Denoising HURTS the primary path.** `ablation_no_denoise` (0.8482) beats `primary_template_gbdt` (0.8083) by ~4 pts. The light spectral-subtraction step in `audio.light_denoise` removes too much call energy on these short delphinid whistles; switching it off recovers the lost signal. This is exactly the kind of finding the ablation was designed to surface — the proposal's emphasis on denoising is not free, and on this dataset it is actively harmful.

The classifier-only ablation (`ablation_no_template_features` = MFCC + spectral + **GBDT**) scored 0.7927 — about 2 pts below `baseline_mfcc_svm` (same features, SVM). The two together say: at the current sample size, MFCC + SVM remains the strongest *classical* baseline; the **template features add about 1.5 pts** when paired with GBDT (0.808 vs 0.793).

**Artifacts (Night 2):**
- `outputs/reports/run_summary.md` — macro + per-fold metrics tables + Defense Discussion appendix (via `scripts/augment_run_summary.py`).
- `outputs/metrics/summary_metrics.csv` and `per_class_metrics.csv` — full numeric metrics for all 4 runs.
- `outputs/metrics/confusion_matrix/{primary_template_gbdt,baseline_mfcc_svm,ablation_no_template_features,ablation_no_denoise}.csv` — per-run confusion matrices.
- `outputs/figures/confusion_matrix.png` — primary-run confusion matrix figure (F7).
- `outputs/figures/confusion_matrix/<run_id>.png` — per-run confusion matrix figures.
- `outputs/figures/per_class_f1_bars.png` — per-class F1 across all four runs (F6).
- `outputs/figures/template_matches/*.png` — 4 representative panels (2 correct + 2 wrong) auto-generated by `cli._generate_template_match_figures` (F8).
- `outputs/reports/data_inventory.md` — full inventory of the mirror snapshot + selected species (F1).
- `outputs/metrics/class_sample_counts.csv` — class-by-class sample counts (F1 source).
- `outputs/archive/night1_20260515/` — Night 1 outputs preserved unmodified for audit.
