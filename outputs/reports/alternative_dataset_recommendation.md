# Alternative-dataset recommendation (2026-05-17)

> **Correction (October 2026, publication pass).** The DCLDE 2011 clips used here are 4 s windows cut
> from long source recordings, and folds were assigned per window, not per recording. In the 1,454-clip
> expanded manifest all 15 DCLDE source recordings have windows in all five folds; in the 1,125-clip
> DCLDE-only benchmark all 30 source recordings span several folds. The DCLDE-based numbers are therefore
> not valid generalisation estimates. See the top-level README, section 3.

Ordered recommendations following the pack's Stage 5 schema. Each item
includes **why**, **expected effort**, **expected benefit**, and the
**next pack** that should action it.

## 1. Most useful NOW → **DCLDE 2011 Annotated Odontocete Whistles**

- **Why:** the only candidate that combines all of (a) ≥3 species
  overlapping our 8-class Watkins set, (b) per-file species labels that
  are immediately usable, (c) per-whistle contour boundaries (so we can
  cut 4-s clips around real whistles without manual segmentation), and
  (d) annotated subset small enough to download in a scoped follow-up
  (5-20 GB). The overlap includes `common_dolphin` — the smallest
  bottleneck class in our HF mirror (n=52) — so an additional 100s of
  clips of common dolphin whistles directly attacks the residual
  error pool the gap analysis flagged.
- **Expected effort:** medium.
  1. Scoped download (gsutil rsync) of 86 annotated files for the 3
     overlap species: ~5–20 GB, 1–4 hours of bandwidth.
  2. Install `silbidopy` (pure-Python parser for the `.ann` binary
     format) — a small dep.
  3. Cut each file into 4-s clips around contour-occupied regions;
     resample to 22 050 Hz; waveform-hash dedup against HF (no
     overlap expected — different hydrophones / geographies).
  4. Append unique clips to `data/manifest_dclde2011_candidates.yaml`
     and a parallel split CSV.
  5. Re-run `primary_template_gbdt_ensemble_equal` on the expanded
     manifest with the locked baseline untouched.
- **Expected benefit:** plausible 1–3-point macro-accuracy lift on
  Watkins 8-class if the new clips share the right whistle character;
  bigger lift on per-class F1 for the 3 overlap species. **Not
  guaranteed to clear 0.93** — `white_sided_dolphin` (the structural
  floor at n=55) is *not* in DCLDE 2011 and remains a ceiling on
  macro F1. Realistic ceiling = high 0.91–0.92 range; 0.93 still
  needs WHOI master tapes or another source for white-sided dolphin.
- **Next step:** "DCLDE 2011 scoped
  download + candidate manifest" (T-531 in `tasks/todo.md`). Pack
  should:
  - download only the dev+eval subset for 3 overlap species,
  - install `silbidopy` into the existing venv,
  - cut clips around contours, dedup, build candidate manifest,
  - run a single comparison evaluation against the locked split *and*
    against a new DCLDE-only split,
  - keep all locked Night-3 artefacts unchanged.

## 2. Best for SECOND BENCHMARK → **DCLDE 2011 evaluation split** (preferred) / **DCLDE 2022 HICEAS** (runner-up)

### 2a. DCLDE 2011 evaluation split (preferred — cheap and clean)

- **Why:** the 7-species eval split (spinner, common-short-beaked,
  common-long-beaked, melon-headed, Atlantic spotted, bottlenose
  Palmyra, bottlenose SoCal) is methodologically distinct from
  Watkins Best-of (different hydrophones, different geographies, real
  whistle contours rather than curated cuts) and small enough to
  evaluate end-to-end. Running our locked
  `primary_template_gbdt_ensemble_equal` on this split (with its own
  per-file species labels) shows "the method generalises beyond
  Watkins Best-of" — the strongest available scientific claim short of
  a new manual annotation effort.
- **Expected effort:** low–medium (subset of the route 1 download is
  already there).
- **Expected benefit:** stronger thesis story; shows the method works
  on real field whistles, not just curated Best-of clips.
- **Next pack:** same as route 1 — the candidate-manifest pack also
  produces the eval-split benchmark.

### 2b. DCLDE 2022 HICEAS (runner-up — for second benchmark only)

- **Why:** the 8 TB Hawaiian towed-array corpus is the most rigorous
  test of "method works on field PAM data with per-encounter species
  labels and real recording conditions". Covers likely 5–6 of our 8
  target species.
- **Expected effort:** high (4 TB FLAC + Excel-based encounter mapping
  + per-encounter clip cutting + species-purity handling for
  multi-species encounters).
- **Expected benefit:** stronger generalisation claim; risk of
  lower per-clip purity than DCLDE 2011.
- **Next step:** "DCLDE 2022 scoping +
  Excel decode". This pack must NOT download the 4 TB FLAC. It
  should:
  - download `DCLDE2020_DetectionData.xlsx` (778 KB) + the deployment
    PDF (690 KB),
  - decode the Excel to a per-encounter species table,
  - intersect with our 8 target species and report the encounter
    count + estimated FLAC file count + bandwidth budget,
  - decide whether the scoped FLAC download is worth a follow-up pack.

## 3. Best for PRETRAINING / method validation → **DCLDE 2011 whistle contours** (also serves route 1) / **NOAA NCEI SanctSound dolphin subset** (long-term)

### 3a. DCLDE 2011 whistle contour ground truth

- **Why:** DCLDE 2011's per-whistle contour annotations are
  ground-truth for *exactly* what our template-matching feature
  pipeline emulates. We can compare
  `template_match_features_batch` similarity output against ground-truth
  contours on the same audio (precision / recall of contour retrieval).
  We can also use the dev contour set to **learn discriminative
  templates** (instead of greedy template selection on raw
  spectrograms), then apply them to Watkins.
- **Expected effort:** low–medium (the dataset and tooling are the
  same as route 1).
- **Expected benefit:** method-validation evidence (not a Watkins
  accuracy lift). Useful for the thesis methodology chapter.
- **Next pack:** same as route 1; just adds a `contour_validation/`
  sub-report under `outputs/reports/`.

### 3b. NOAA NCEI PAD Archive — dolphin subset

- **Why:** large, multi-deployment, per-species filename-encoded clips
  across several US national marine sanctuaries.
- **Expected effort:** **high — requires human portal interaction**.
  The interactive Passive Acoustic Data Map at
  `ncei.noaa.gov/maps/passive-acoustic-data/` is not autonomously
  scrapeable; per-clip product downloads typically go through
  `pad.info@noaa.gov`.
- **Expected benefit:** large-scale dolphin pretraining pool; long-term
  improvement to baseline / pretraining encoder.
- **Next pack:** **human-driven** — not actionable from autonomous
  packs. Recorded as future work.

## 4. NOT worth pursuing for 8-class delphinid task

| dataset | reason |
|---|---|
| DCLDE 2018 (GofMX HARP) | likely beaked/sperm whales; 0 delphinid overlap |
| DCLDE 2015 (CINMS HARP) | HF/LF detector outputs; 0 delphinid overlap |
| DCLDE 2013 (NEFSC SBNMS) | right-whale focus; 0 delphinid overlap |
| DCLDE 2027 (killer / fin / right whales) | 0 of our 8 species |
| Orcasound | single-species (killer whales); CC BY-NC-SA license |
| MobySound | unreachable; superseded by NOAA bucket for DCLDE data |
| Hugging Face `cetacean` search | no new bioacoustic datasets surfaced |

## Bottom-line ranking

1. **DCLDE 2011 — most useful now (A) + best second benchmark (B) + good for method validation (C).**
2. DCLDE 2022 HICEAS — promising B + C but blocked by 4 TB scale; needs a scoping pack first.
3. NOAA NCEI SanctSound dolphin subset — long-term route, needs human portal work.
4. Everything else: not worth pursuing for the 8-class task.

## Honest caveat on the 0.93 target

Even the **most useful** route (DCLDE 2011) is **not guaranteed** to
push macro accuracy to ≥ 0.93. The bottleneck class
`white_sided_dolphin` (n=55 in Watkins) has **zero overlap with any
probed dataset** in this pack. WHOI master tapes remain the only known
route for `white_sided_dolphin`, `striped_dolphin`, `clymene_dolphin`,
and the pilot whales. The realistic ceiling from DCLDE 2011 alone is
high 0.91–0.92 macro accuracy; clearing 0.93 will still need WHOI to
return from maintenance, or a separate manually-annotated source for
white-sided dolphin (e.g., from NOAA NCEI's NEFSC right-whale PAM
deployments, which incidentally record Atlantic white-sided dolphin
calls).
