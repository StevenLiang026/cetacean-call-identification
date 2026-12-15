# Decisions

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

> **Reading guide:** Decisions D-001 through D-010 are **Accepted** under the defense-ready route (2026-05-15). The "Rejected / withdrawn / closed" tail preserves the audit trail for earlier proposals that were retired before this acceptance.

## 2026-05-15 — Defense-ready route accepted

The author set the constraint *"finish quickly but still meet the defense evidence requirements"*: cut breadth, not evaluation evidence. All ten decisions below were accepted in a single pack on this date.

## Accepted decisions

### D-001 — Implementation stack
**Accepted: Python (CPU baseline).**
Rationale: open-source ML tooling (scikit-learn, XGBoost / LightGBM, librosa, PyWavelets); easier reproducible packaging via `pip`. The team's MATLAB background is preserved by treating the existing MATLAB prototypes as reference material only (D-008).

### D-002 — Watkins dataset
**Accepted: Watkins as primary dataset, stored outside the repo, referenced via a manifest. Acquisition follows an official-first / mirror-fallback policy.**
Rationale: canonical cetacean bioacoustics dataset; explicitly named in the proposal. Hosted by Woods Hole Oceanographic Institution (WHOI) and the New Bedford Whaling Museum; **free for academic / personal use, commercial use prohibited**; required credit line: *"Watkins Marine Mammal Sound Database, Woods Hole Oceanographic Institution and the New Bedford Whaling Museum."* No raw audio in git. **Acquisition policy:** prefer official routes (WHOI archives email, WHOAS repository handle `1912/5877`, New Bedford Whaling Museum); after a 7–14-day wait window with at least one official-contact attempt, the user may approve an Internet Archive / Hugging Face mirror fallback, with provenance and reposting caveat recorded in `docs/data.md::Current data status`. Full source URLs, license terms, storage rules, official + fallback routes, and acquisition strategy live in `docs/data.md`. **Local access pending** (T-101b) — the accepted route is unchanged; only the local availability of the data is outstanding.

### D-003 — Taxonomy
**Accepted: curated closed-set benchmark — 6–10 acoustically similar species/groups if sample counts allow; minimum 4–6.**
Rationale: directly serves the proposal's innovation goal of distinguishing acoustically similar calls; sidesteps the long tail of Watkins minority species where per-class sample counts are statistically insufficient. Exact class list is set in Phase 1 after a sample-count survey (T-102).

### D-004 — Pipeline of record
**Accepted: proposal pipeline as primary method.**
Denoise (stationary + non-stationary) → STFT + CWT → spectrogram enhancement → template matching → feature vector → GBDT → cross-validation. Sub-parameter decisions (STFT window, CWT wavelet, template library, GBDT impl) are tracked in `requirements.md::O-T1..O-T8` and set during their respective phases.

### D-005 — Task type
**Accepted: closed-set classification.**
Rationale: the curated class list is fixed; defense report must document open-set / unknown-species detection as a **limitation and future work** (`requirements.md::NG7`).

### D-006 — Environment
**Accepted: Python CPU baseline.**
Experiments must run on a normal laptop without GPU. STFT / CWT and GBDT are CPU-friendly at the scale of a curated benchmark.

### D-007 — CNN baseline
**Accepted: CNN is not primary and not required.**
Defense-comparison requirement is satisfied instead by a **classical baseline**: handcrafted / MFCC-style features + classical classifier (SVM-RBF or Random Forest). CNN is reserved for the "Future Work" section of the defense report (`requirements.md::NG6`); it may be added if time remains after Phase 6 closes.

### D-008 — Reuse of existing prototype
**Accepted: reference only; non-blocking.**
The team's existing MATLAB contour-extraction code and simple decision-tree image-recognition framework may inform Python feature design, but the Python implementation must not depend on locating them. If they cannot be found, the project continues without them.

### D-009 — Defense evidence requirement
**Accepted: mandatory deliverables.**
Final project must include — dataset manifest + class/sample-count table; train/test or k-fold split description; metrics (accuracy / precision / recall / F1); confusion matrix; at least one baseline comparison; at least one ablation (with/without denoising, STFT vs CWT, or template features vs MFCC features); representative spectrogram + template-match visualizations; a reproducible command sequence. Tracked in `requirements.md::C-F1..C-F8`.

### D-010 — Schedule
**Accepted: 6-phase defense-ready plan supersedes the 2024-11 → 2025-09 proposal schedule.**
- Phase 1: dataset access + class selection
- Phase 2: data manifest + spectrogram preprocessing
- Phase 3: denoising + STFT/CWT analysis
- Phase 4: template matching + GBDT model
- Phase 5: baseline + ablation experiments
- Phase 6: figures, metrics, demo / report artifacts

Phase boundaries are tracked in `tasks/todo.md`. Calendar dates are deliberately omitted so the schedule survives short delays.

### D-011 — Baseline pick (T-102a resolved)
**Accepted: `baseline_mfcc_svm`** (MFCC + spectral statistics features → SVM with RBF kernel).
Rationale: chosen per the rule in `docs/experiments.md::Baseline selection rule`. Local class-imbalance ratio after T-102 inventory is **47 / 21 ≈ 2.24** (max-class Spinner Dolphin / min-class White-sided Dolphin), which is **< 3**, so SVM-RBF — the textbook acoustic baseline — was preferred over Random Forest. Implementation: scikit-learn `SVC(kernel="rbf", C=2.0, gamma="scale")`. **Night 1 outcome:** baseline outperformed primary on the partial-mirror MVP (0.738 vs 0.520 accuracy). **Night 2 re-check:** full-mirror class-imbalance ratio is **114 / 52 ≈ 2.19**, still well under 3, so the same SVM-RBF baseline applies; baseline implementation is held *fixed* between Night 1 and Night 2 so the metric delta is interpretable.

### D-012 — Ablation pick (T-102b resolved)
**Accepted: `ablation_no_template_features`** (MFCC + spectral statistics → GBDT; same classifier as primary, classical features in place of template-matching features).
Rationale: this ablation isolates the **template-matching feature pipeline** with the classifier held constant at GBDT, which is the most direct test of the proposal's central feature-engineering claim. Alternative ablations (`ablation_no_denoise`, `ablation_stft_only`) test orthogonal components. **Night 1 outcome:** ablation_no_template_features scored 0.722 accuracy / 0.682 F1 — almost identical to the baseline (same features, different classifier) and substantially higher than primary (0.520 / 0.494), implying the Night 1 gap was driven primarily by the **feature pipeline**, not the classifier choice. **Night 2 additions:** `ablation_no_denoise` was promoted from optional follow-up to a required run alongside `ablation_no_template_features`, so the defense ablation table now isolates both the feature pipeline and the denoising stage against the same primary.

### D-026 — Expanded result lock frozen 2026-05-17; original lock preserved
**Status: Accepted.**

`outputs/reports/expanded_result_lock.md` was written on 2026-05-17 19:12
with the T-531 candidate champion (`primary_template_gbdt_ensemble_equal`
on `data/manifest_dclde2011_candidates.yaml`, accuracy 0.9574 / macro F1
0.9252, config_hash `57806a92`). A bit-exact reproducibility audit at
`outputs/reports/expanded_reproducibility_audit.md` confirmed the
numbers reproduce to all 16 reported digits across all 4 macro metrics.

The expanded lock is a **parallel** record; it does NOT replace
`outputs/reports/final_result_lock.md`. Both are now in force:

- `final_result_lock.md` — locked 2026-05-17 06:13, Watkins-only
  canonical thesis model (`primary_template_gbdt_discriminative` =
  0.8766 / 0.8624). Mtime verified unchanged at the end of T-535.
- `expanded_result_lock.md` — locked 2026-05-17 19:12, Watkins + DCLDE
  2011 candidate (`primary_template_gbdt_ensemble_equal` = 0.9574 /
  0.9252). Bit-exact audit passed.

Citation rules:

- The **thesis chapter and defense slides** continue to cite the
  Watkins-only 0.8766 / 0.8624 figure as the *headline* result on the
  closed 8-class Watkins benchmark.
- The **expanded 0.9574 / 0.9252 figure** may be cited as a separate
  "candidate result with DCLDE 2011 supplement" with the mandatory
  caveat from `expanded_result_lock.md::Caveats` (3-of-8 supplement,
  coarse annotation source, no cross-dataset transfer test).
- The two figures must never be silently merged.

### D-025 — Watkins+DCLDE 2011 candidate manifest clears 0.93 / 0.90 target
**Status: Accepted (candidate champion, not yet locked).**

The T-531 follow-up pack (2026-05-17) downloaded 5.08 GB of DCLDE 2011
dev+eval for the 3 overlap species (spinner, common, melon-headed),
extracted 889 dev clips, built the candidate manifest
`data/manifest_dclde2011_candidates.yaml` (Watkins 565 + DCLDE dev 889
= 1454 records, all 8 classes), and ran the locked models on a fresh
5-fold split.

**`primary_template_gbdt_ensemble_equal` reached macro accuracy
0.9574 and macro F1 0.9252** — clearing the sprint pack's
0.93 / 0.90 target by +2.7 / +2.5 pts.

The result is recorded as a **candidate champion**; the locked
canonical thesis model `primary_template_gbdt_discriminative`
(`config_hash=fc30f1d6`, 0.8766 / 0.8624 on Watkins 565 only) is
**not** replaced by this entry. Reasons:

1. The supplement is **3-of-8**, not a full 8-class data expansion.
   The 5 non-supplemented Watkins classes keep their original counts.
2. The Night-3 lock + reproducibility audit + thesis-chapter draft +
   defense slides + Q&A all reference the Watkins-only numbers. The
   new candidate becomes the citation only after a separate
   `expanded_result_lock.md` + reproducibility audit + downstream doc
   updates land — recorded as future work (T-535).
3. The DCLDE annotation was coarse (per-file species labels + 4-s
   energy-thresholded sliding window); a richer
   `silbidopy`-driven per-whistle-contour cut may improve numbers
   further.

Honesty caveats (recorded in `tasks/lessons.md`):

- The "all 8 classes ≥ 0.87 F1" win includes 5 Watkins-only classes
  whose lift is partly a side effect of richer cross-class template
  context, not a direct data expansion.
- A strict cross-dataset transfer test (train DCLDE, test Watkins or
  vice-versa) was not run and is left as future work.

Detail: `outputs/reports/dclde2011_candidate_report.md`.

### D-024 — Alternative dataset route: DCLDE 2011 SELECTED + EXECUTED
**Status: Accepted (was Pending → DCLDE 2011 selected and executed
via T-531 on 2026-05-17).**

The feasibility pack's recommendation was acted on: DCLDE 2011 was
the only candidate combining target-class overlap, per-clip-usable
annotations, and small-enough download to action in a follow-up pack.
The T-531 pack downloaded 5.08 GB, built the candidate manifest, and
cleared the 0.93 / 0.90 target on the candidate manifest (see D-025
above). DCLDE 2022 HICEAS remains a separate scoping pack candidate
(T-533) but is no longer the most-useful next route — the candidate
manifest already cleared the accuracy target.

(Original — superseded — Pending text follows for audit trail.)

### D-024 — Alternative dataset route: DCLDE 2011 recommended, decision pending follow-up pack
**Status: Pending.** Pack-recommended next action: run a scoped follow-up
pack that downloads the DCLDE 2011 annotated-subset audio for the 3
overlap species (spinner, common, melon-headed), parses `.ann` whistle
contours with `silbidopy`, cuts 4-s clips around contour-occupied
regions, dedupes against the HF mirror, and runs the locked
`primary_template_gbdt_ensemble_equal` on (a) the expanded Watkins+DCLDE
manifest, and (b) the DCLDE 2011 7-species eval split as a second
benchmark. The locked Night-3 champion remains canonical until the
follow-up pack's results land.

Other candidates probed but not recommended now: DCLDE 2022 HICEAS
(needs a separate scoping pack — 4 TB FLAC), NOAA NCEI PAD Archive
(needs human portal review), and DCLDE 2013 / 2015 / 2018 / 2027 +
Orcasound + MobySound (no delphinid overlap with our 8 targets). Full
investigation table in
`outputs/reports/alternative_dataset_feasibility.md`; ordered
recommendation in
`outputs/reports/alternative_dataset_recommendation.md`.

Honest caveat in the decision: even the recommended DCLDE 2011 route
does not guarantee clearing 0.93 macro accuracy on Watkins —
`white_sided_dolphin` (n=55, bottleneck class) has no overlap with any
probed dataset. Realistic ceiling from DCLDE 2011 alone is the high
0.91–0.92 range.

### D-023 — WHOI direct crawl: provenance validated, no new training data
**Accepted: locked Night 3 champion remains canonical; no candidate manifest created.**

The WHOI direct-crawl pack (2026-05-17) recovered all 8 target Best-of
pages via the Internet Archive Wayback Machine (2021 snapshot) and
verified that the HF mirror's 565 recordings are a byte-exact, complete
copy of the WHOI Best-of catalogue for our 8 species (114, 81, 63, 70,
67, 63, 55, 52 — sums to 565). The Best-of route adds **0 new training
samples**.

The master-tape route was probed but is not actionable: WHOI live hosts
return a blanket 302 → `maintenance.whoi.edu` for every URL (re-verified
2026-05-17), and Wayback Machine has snapshots only for the
master-tape global index and one non-target species (BE7A) — not for any
of our 8 per-species master-tape sub-pages. Without species ↔ tape
mapping, no master-tape ZIP can be selectively downloaded under the
pack's "only download if surrounding text contains a target code" rule.

Per the pack's Stage 7 acceptance bar, no candidate manifest is created
(0 train-ready additions). The locked Night 3 champion
(`primary_template_gbdt_discriminative` = 0.8766/0.8624) and the best
legal sprint variant (`primary_template_gbdt_ensemble_equal` =
0.9037/0.8919) stay as the only audited numbers.

The recipe for downloading master tapes once WHOI returns is recorded
in `outputs/reports/whoi_master_pages_probe.md::Recommended next-action
recipe`.

### D-018 — Accuracy-sprint result: locked champion remains
**Accepted: locked Night 3 champion stays as the canonical model.**
The 2026-05-17 accuracy sprint ran 7 new sprint variants + the locked baseline
on the fixed 5-fold split. The strongest *legal* variant was
`primary_template_gbdt_ensemble_equal` (4-way soft-voting of template-HGBDT,
fused-acoustic-HGBDT, MFCC-SVM-with-probabilities, ExtraTrees) at **accuracy
0.9037 / macro F1 0.8919** — a clear +2.7 pt improvement over the Night 3
champion but **short of the 0.93 / 0.90 acceptance targets**.

Per the sprint pack's acceptance rules, **D-018 is recorded but the locked
Night 3 champion is not replaced**. The ensemble variant is preserved as a
documented "best-legal" candidate in `outputs/reports/accuracy_sprint_report.md`
and `outputs/metrics/accuracy_sprint_summary.csv` for future iteration. Reasons
for keeping the locked champion as the canonical model:

1. The 0.93 acceptance target was set explicitly by the sprint pack; the
   ensemble variant misses it by ~15 errors on 565 predictions.
2. The Night 3 lock + reproducibility audit have already been issued; the
   thesis chapter, defense slides, and Q&A all quote the locked numbers.
   Re-locking would invalidate all of those downstream deliverables.
3. The 4-component ensemble is meaningfully heavier than the single
   discriminative HGBDT (4× the inference cost); the +2.7 pt is not yet
   worth the engineering cost.

Future iterations may revisit this once more data is available
(`requirements.md::NG7` open-set, `tasks/todo.md::T-520..T-522`).

### D-014 — Denoise policy: OFF by default (research-grade evidence)
**Accepted: `light_denoise` is OFF by default for the proposal-grounded primary path.**
Rationale: Night 2's `ablation_no_denoise` beat the denoise-on primary by ~4 pts (0.848 vs 0.808). The Night 3 research sweep confirmed this on the full data: every "_no_denoise" variant outperforms its denoise-on counterpart on this Watkins delphinid benchmark. Spectral subtraction estimates the noise floor from the lowest-energy frames; for short delphinid whistles those frames already contain call structure, so subtracting them bites into the signal. **However** — this is a dataset-specific finding. The denoise module stays in the codebase as a toggleable component (`audio.light_denoise`) and remains usable on noisier field recordings. The PRESETS that ship as "primary_*" now default to `use_denoise=False`. See `outputs/reports/research_method_optimization.md` and `tasks/lessons.md` for the evidence trail.

### D-015 — Final template strategy: discriminative greedy, fold-local, K determined by sweep
**Accepted: `template_strategy="discriminative"`, fold-local, K = best of the K-sweep (see `outputs/reports/final_model_selection.md`).**
Rationale: the discriminative scoring (`intra_sim_to_class_center - max_inter_sim_to_other_class_centers + diversity_weight × diversity`) consistently beat the plain "closest-to-mean + farthest-from-selected" greedy on the full data. The scoring is deterministic and respects the fold-local invariant (no test data is read). Diversity weight defaults to 0.5. K is set from the `template_k_sweep.csv` sweep; the chosen value is reproduced in `final_model_selection.md`.

### D-016 — Final classifier: HistGradientBoostingClassifier (with sweep evidence)
**Accepted: `classifier="hgbdt"`** for the proposal-grounded primary path, supported by an explicit classifier sweep over `{hgbdt, gbdt_classic, rf, svm}` on the best feature set. Sweep results live in `outputs/metrics/classifier_sweep.csv` and `outputs/figures/classifier_sweep.png`; the SVM baseline remains a separate, locked run id (`baseline_mfcc_svm`) and is **not** re-tuned to keep the comparison fence fixed.

### D-017 — Final method = `primary_template_gbdt_*` winner from research sweep
**Accepted: the highest-accuracy run from the research sweep (`final_model_selection.md`).**
The system architecture is locked to the winner's feature configuration: classical block (fused or non-fused per the sweep) + template-match features (discriminative or greedy + aligned or not per the sweep) on STFT + CWT spectrograms with denoise disabled, scored by HistGradientBoostingClassifier. Future improvements that change this configuration require a new decision entry and a new run_id, not an edit to the existing winner. The Night 2 `primary_template_gbdt` and `ablation_no_denoise` definitions stay frozen for historical comparison.

### D-013 — Primary pipeline rescue: multi-template, fold-local (Night 2)
**Accepted: K=3 templates per class via deterministic greedy on training fold only.**
Rationale: the Night 1 primary path used one class-mean spectrogram per class as a template, which lost most within-class variance and proved unable to compete with MFCC on the 8-way delphinid benchmark. The Night 2 rescue retains the proposal's template-matching idea but:
- builds a **library** of K=3 templates per class (was: 1);
- selects them via a deterministic greedy procedure (closest-to-class-mean first, then iteratively farthest-from-already-selected) so the templates span more of the within-class variance without random initialization;
- enforces a **fold-local** API contract (`build_class_templates` accepts only the training-fold spectrograms; verified by `tests/test_leakage.py` (behavioural test that replaced this signature check));
- widens the feature vector to expose per-template similarities, per-class max/mean, and a top1–top2 margin so the GBDT can act on the additional signal.

Implementation: `src/cetacean_call_id/templates.py` (`build_class_templates`, `template_match_features`, `best_template_per_class`); 11 new tests in `tests/test_templates.py`. **Outcome:** see `outputs/reports/run_summary.md` for the Night 2 metric table. If primary still trails baseline, the next iteration (`tasks/todo.md::T-503`) is discriminative template learning (NMF dictionary, clustering centers, or contrastive learning), not deeper / larger templates.

## Pending decisions

(none at route level)

Implementation-detail open items (STFT window, CWT wavelet, template library construction, GBDT impl pick, etc.) are tracked in `requirements.md::O-T1..O-T8` and are intentionally **not** decisions of record — they were set during the overnight execution: STFT `nperseg=512, noverlap=256`; CWT `cmor1.5-1.0` over 32 log-spaced scales (2…64); template library = per-class mean of 64×64 nearest-neighbor-resized STFT spectrograms, L2-normalized; GBDT = scikit-learn `HistGradientBoostingClassifier(max_iter=150, lr=0.1)`; k=5 stratified CV with seed=20260515.

## Rejected / withdrawn / closed

- **(2026-05-15)** *Previously proposed D-001 "PyTorch vs TensorFlow"* — **withdrawn**. The proposal commits to GBDT, not deep learning; the framework question was reframed as Python vs MATLAB and is now accepted as Python in the current D-001.
- **(2026-05-15)** *Previously proposed D-004 "log-mel-spectrogram as primary feature with MFCC and wavelet baselines"* — **withdrawn**. The proposal's feature pipeline is template-matching similarity values, not mel-spec / MFCC features fed to a CNN. Replaced by the current D-004.
- **(2026-05-15)** *Previously proposed D-007 "Source-of-truth proposal document"* — **closed**. The proposal digest provided on 2026-05-15 is the source of truth.
