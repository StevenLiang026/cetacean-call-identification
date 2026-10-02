# Requirements

> **Development record (May 2026), annotated in the October 2026 publication pass.** Where this file and the
> top-level README differ, the README is correct. In particular: the DCLDE 2011 results described here are not
> valid generalisation estimates, because clips cut from one source recording fall in several folds (README,
> section 3); the fold file was drawn uniformly at random per recording, not stratified by species; gains quoted
> against a baseline of 0.8135 use an earlier 530-recording run, while the 565-recording baseline is 0.8233;
> lock checks use SHA-256 rather than modification time; audio may live in the git-ignored `data/raw/` inside
> the repository, and a manifest's `local_root` may be repository-relative.

> **Reading guide:** All items in "Confirmed" reflect the project's accepted defense-ready route (see `docs/decisions.md::D-001..D-010`). Remaining "Open implementation details" are parameter-tuning items to be set during implementation phases, not route-level uncertainties.

## Confirmed (defense-ready route, accepted 2026-05-15)

### A. Purpose and scope

- **C-P1.** Research project applying passive acoustic monitoring + machine learning to detect and classify cetacean (whale and dolphin) vocalizations.
- **C-P2.** End-use motivation: species distribution monitoring and conservation.
- **C-P3.** Signal types in scope: cetacean social signals, whistles, and clicks. Emphasis on **distinguishing acoustically similar calls** across species/subspecies.
- **C-P4.** Innovation goals: (a) optimize feature extraction for acoustically similar species; (b) reduce manual identification cost; (c) improve discrimination of similar cetacean calls; (d) reduce missed and false detections.
- **C-P5.** Project is scoped to be **defense-ready** (final-defense grade), not merely "able to run." Evaluation evidence in §F is mandatory.

### B. Data

- **C-D1.** Primary dataset: **Watkins Marine Mammal Sound Database** (~2000 recordings, 60+ marine mammal species). Stored **outside the repo**; referenced via local manifest. **Local copy not yet present as of 2026-05-15** — source URLs, license terms, and storage rules in `docs/data.md`; acquisition is blocked on `tasks/todo.md::T-101b`.
- **C-D2.** Recordings are commonly noisy → denoising is a core pipeline step.
- **C-D3.** **Curated closed-set benchmark**: target 6–10 acoustically similar species/call-groups if sample counts allow; minimum 4–6. No raw audio in git. **Provisional 8-class shortlist selected 2026-05-15** (Spinner / Striped / Long-Finned Pilot / Short-Finned Pilot / Clymene / Melon Headed / White-sided / Common Dolphin) — all odontocetes/delphinids with built-in *Stenella* and *Globicephala* similar-species pairs. The shortlist is **pending local download and inventory** (`tasks/todo.md::T-101b` → `T-102`); the final class list lives in the "Class selection table" of `docs/data.md`.

### C. Algorithm pipeline (primary)

- **C-A1.** Denoising: stationary (ocean-noise model + spectrum normalization) + non-stationary (spectral subtraction / Wiener filtering with online noise estimation).
- **C-A2.** Time-frequency analysis: STFT (per-signal-type window) + CWT (frequency-adaptive resolution).
- **C-A3.** Time-frequency features: fundamental and harmonic frequency, bandwidth, spectrogram contour, frequency trajectory.
- **C-A4.** Spectrogram preprocessing: time-frequency processing → outlier removal → contrast enhancement.
- **C-A5.** Template matching of enhanced spectrograms against a library of whistle / call templates → similarity values + positions.
- **C-A6.** Feature vector built from those similarity values + positions.
- **C-A7.** Classification: **Gradient Boosting Decision Trees (GBDT)** — scikit-learn / XGBoost / LightGBM, choice deferred to Phase 4.

### D. Algorithm pipeline (baseline, for defense comparison)

- **C-B1.** Classical handcrafted / MFCC-style features: MFCCs, spectral centroid, bandwidth, rolloff, zero-crossing rate, RMS energy.
- **C-B2.** Classical classifier: SVM (RBF kernel) or Random Forest, choice deferred to Phase 5.
- **C-B3.** The baseline shares the dataset, the train/test split, the seed, and the denoising stage with the primary path; differences are isolated to **features** + **classifier**.

### E. Engineering

- **C-E1.** Language: **Python** (CPU baseline; no GPU required).
- **C-E2.** Experiment configuration: YAML files, one per run, with seed.
- **C-E3.** Reproducibility: each result artifact references its config hash, dataset version, and environment snapshot.
- **C-E4.** No commit of raw recordings, large feature caches, or model checkpoints to the repo.

### F. Defense evidence (mandatory)

The final project must produce **all** of the following:

- **C-F1.** Dataset manifest + per-class sample-count table → `data/manifest.yaml` (schema in `docs/data.md::Phase 2 Manifest and Artifact Contract`; example `docs/data-manifest.example.yaml`).
- **C-F2.** Train/test or k-fold split description (deterministic, seeded, species-stratified) → `data/splits/seed_20260515_fold_assignments.csv` (columns: `recording_id, class_id, fold, split, source_subset`).
- **C-F3.** Metrics: accuracy, precision, recall, F1 — per class **and** macro-averaged → `outputs/metrics/summary_metrics.csv` (macro / per-fold) + `outputs/metrics/per_class_metrics.csv` (per-class).
  - **2026-05-17 status note.** Two locks now exist: the Watkins-only canonical lock (`outputs/reports/final_result_lock.md`, `primary_template_gbdt_discriminative` = 0.8766 macro acc / 0.8624 macro F1 on 565 recordings) and the expanded Watkins+DCLDE 2011 candidate lock (`outputs/reports/expanded_result_lock.md`, `primary_template_gbdt_ensemble_equal` = **0.9574 macro acc / 0.9252 macro F1** on 1454 records). The 93%/90% target was **reached on the expanded candidate manifest, not on the Watkins-only manifest** — the supplement covers 3 of the 8 target classes. The Watkins-only thesis headline (0.8766) is preserved unchanged.
- **C-F4.** **Confusion matrix** → `outputs/metrics/confusion_matrix.csv` (numeric) + `outputs/figures/confusion_matrix.png` (figure).
- **C-F5.** At least one **baseline comparison** (classical features + classical classifier vs template-matching + GBDT) — the canonical run IDs (`baseline_mfcc_svm` or `baseline_mfcc_rf` vs `primary_template_gbdt`) and the selection rule are defined in `docs/experiments.md`. Both runs write into the metrics CSVs with distinct `run_id`s.
- **C-F6.** At least one **ablation** — pick one of `ablation_no_denoise`, `ablation_stft_only`, or `ablation_no_template_features` per the selection rule in `docs/experiments.md`. Recorded as distinct `run_id`s in the metrics CSVs; delta-summary appended to `outputs/reports/run_summary.md`.
- **C-F7.** Representative spectrogram + template-match visualizations → `outputs/figures/example_spectrograms/` (open) and `outputs/figures/template_matches/` (**produced 2026-05-16 Night 2** — `cli._generate_template_match_figures` auto-emits ≥4 panels per primary run, mixing high-margin correct and low-margin/wrong predictions).
- **C-F8.** Reproducible command sequence (single shell command or short script that runs the end-to-end pipeline on a curated dev subset) → documented in `README.md::Usage` and reproduced verbatim at the bottom of `outputs/reports/run_summary.md::Defense discussion / Reproducible command` (added by `scripts/augment_run_summary.py` after Night 2).

### G. Existing team artifacts (reference only)

- **C-G1.** Small-sample contour-feature extraction and a simple decision-tree image-recognition framework exist from prior team work (MATLAB-based). They are **reference material only** for feature-design intuition; the Python implementation must **not block** on locating or porting them (`decisions.md::D-008`).

## Non-goals (defense limitations to be documented)

- **NG1.** Real-time or streaming inference.
- **NG2.** Hardware integration (hydrophone capture, on-device deployment).
- **NG3.** Active learning / human-in-the-loop labeling workflows.
- **NG4.** Cross-task reuse with other projects.
- **NG5.** A web UI, API service, or visualization dashboard beyond the static figures required by §F.
- **NG6.** **CNN / deep-learning classifier as the primary approach** — listed as future work in the defense report, not implemented.
- **NG7.** **Open-set / unknown-species detection** — documented as a limitation; v1 is strictly closed-set.

## Constraints

- **K1.** This documentation update introduces no code, no dependency installs, no model training, no dataset downloads.
- **K2.** Watkins access uses the agreed local manifest path; no auto-download.
- **K3.** Stay inside `cetacean-call-identification/`; do not modify sibling projects.
- **K4.** No commit of raw recordings, large caches, or model checkpoints.

## Open implementation details (non-route; set during Phase 2–5)

- **O-T1.** STFT window/hop per signal type (Phase 3).
- **O-T2.** CWT mother wavelet + scale grid (Phase 3).
- **O-T3.** Template library construction strategy + per-species template count (Phase 4).
- **O-T4.** Feature-vector dimensionality and any reduction step (Phase 4).
- **O-T5.** GBDT implementation pick (scikit-learn / XGBoost / LightGBM) (Phase 4).
- **O-T6.** Baseline classifier pick (SVM-RBF or Random Forest) (Phase 5).
- **O-T7.** Cross-validation k value (default 5) and any nested-CV plan (Phase 5).
- **O-T8.** Exact list of selected species/classes (Phase 1, contingent on Watkins per-species sample-count survey).

## Schedule (defense-ready phases; supersedes the 2024-11 → 2025-09 proposal schedule)

| Phase | Goal | Output |
|---|---|---|
| **Phase 1** | Dataset access + class selection | Local Watkins access verified; selected 4–10 classes with sample-count justification |
| **Phase 2** | Data manifest + spectrogram preprocessing | YAML manifest schema, deterministic species-stratified splits, raw → spectrogram code path |
| **Phase 3** | Denoising + STFT/CWT analysis | Denoise module (toggleable), STFT + CWT implementations with chosen parameters |
| **Phase 4** | Template matching + GBDT model | Template library v1, template-match → feature vector → GBDT training pipeline |
| **Phase 5** | Baseline + ablation experiments | Classical baseline trained on the same splits; ≥1 ablation completed; CV metrics tables |
| **Phase 6** | Figures, metrics, demo / report artifacts | Confusion matrices, spectrogram + template-match figures, reproducible run command, defense-ready report appendix |

Calendar dates are deliberately omitted at this stage so the schedule survives short delays. Phase boundaries are tracked in `tasks/todo.md`.
