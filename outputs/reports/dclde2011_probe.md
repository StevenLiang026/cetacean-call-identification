# DCLDE 2011 deep probe (2026-05-17)

## Source

- Bucket: `gs://noaa-passive-bioacoustic/dclde/2011/dclde_2011/`
- Public XML listing endpoint (no auth):
  `https://storage.googleapis.com/noaa-passive-bioacoustic/?prefix=dclde/2011/dclde_2011/&delimiter=/`
- Curator: Marie A. Roch, Yvonne Barkley, Xixin Zhang, Melissa S.
  Soldevilla, Simone Baumann-Pickering, John A. Hildebrand (2025
  re-issue).
- Documentation: `DCLDE2011-README.md`, `DCLDE2011_Overview.md`,
  `DCLDE2011_Acknowledgements.md` (all small markdown, downloadable
  without restriction).

## Dataset scope

- **Task**: annotate toothed-whale **whistles** with detailed
  time-frequency contours (this is *contour extraction*, not direct
  species classification — but species labels are present at the file
  level).
- **Audio sampling**: 192–480 kHz, 16 / 24 / 32-bit.
- **Geography**: Palmyra Atoll, Southern California Bight, mid-Atlantic.
- **Total duration**: ~155+ hours.
- **Annotated subset**: 66 development files + 20 evaluation files (86
  total).
- **Annotation format**: binary `.ann` files, time–frequency pairs every
  ~2 ms per whistle. Readable via Silbido (MATLAB/Java), silbidopy
  (Python), or custom parser.
- **Train/test split**: explicit `development/` (released early) vs
  `evaluation/` (released near the conference).
- **License**: not explicitly stated in the README pulled; per NOAA
  conventions this is a public-domain US-government dataset, but
  citation expected.

## Species coverage vs our 8-class Watkins targets

### `development/` folder (4 species, by common name)

```
dclde/2011/dclde_2011/development/
├── bottlenose/       (Tursiops truncatus)         — NOT in our 8
├── common/           (Delphinus delphis)          — ✅ overlaps common_dolphin
├── melon-headed/     (Peponocephala electra)      — ✅ overlaps melon_headed_whale
└── spinner/          (Stenella longirostris)      — ✅ overlaps spinner_dolphin
```

### `evaluation/` folder (7 species, by scientific name)

```
dclde/2011/dclde_2011/evaluation/
├── delphinus_capensis/                 — long-beaked common, NOT in our 8
├── delphinus_delphis/                  — ✅ overlaps common_dolphin
├── peponocephala_electra/              — ✅ overlaps melon_headed_whale
├── sfrontalis/                         — Atlantic spotted, NOT in our 8
├── stenellalongirostrislongirostris/   — ✅ overlaps spinner_dolphin
├── tursiops_truncatus-palmyra/         — NOT in our 8
└── tursiops_truncatus-socal/           — NOT in our 8
```

### Overlap summary

| our 8-class label | DCLDE 2011 dev | DCLDE 2011 eval | overlap |
|---|:---:|:---:|:---:|
| spinner_dolphin | spinner | stenellalongirostrislongirostris | ✅ |
| common_dolphin | common | delphinus_delphis | ✅ |
| melon_headed_whale | melon-headed | peponocephala_electra | ✅ |
| striped_dolphin | — | — | ❌ |
| clymene_dolphin | — | — | ❌ |
| long_finned_pilot_whale | — | — | ❌ |
| short_finned_pilot_whale | — | — | ❌ |
| white_sided_dolphin | — | — | ❌ |

**3 of 8 of our classes overlap.** Specifically, the bottleneck class
`common_dolphin` (HF mirror n=52, smallest before white_sided) appears
in both dev and eval, plus there's an extra long-beaked common
subspecies in eval — a meaningful expansion of "common dolphin"
training data is realistic.

## Suitability for our three outcomes

### A. Supplement Watkins 8-class

**Partial — for 3 of 8 species only.**

- DCLDE 2011 audio is *long-form*, not pre-cut into per-call clips.
- Annotations are per-whistle *contours*, not per-clip species labels.
  However, species labels are per-file/per-folder, so a "this file
  contains species X" claim is solid.
- To add to our manifest we would need to:
  1. Download per-species annotated audio files (only the dev+eval
     subset, not the full 155 hours).
  2. Cut each long file into ~4 s clips around each whistle (where
     `.ann` contours sit).
  3. Label each clip with the file-level species and add to a
     candidate manifest.
- Expected new clips per overlap species: hundreds to thousands
  (depends on whistle density). Strong potential to lift
  `common_dolphin`, `spinner_dolphin`, `melon_headed_whale` recall on
  our test fold *if* the contour-density-per-file is high.
- **Risk**: cross-corpus domain shift (different hydrophones, sampling
  rates 192–480 kHz vs our 22 050 Hz target, different recording
  conditions). Downstream method would need to resample and re-fit
  templates fold-locally on the new pool.

### B. Second benchmark

**Yes, strong candidate.**

The 7-species evaluation split is a clean, *contour-grounded* benchmark
distinct from Watkins. Running our locked discriminative-templates +
HGBDT method on DCLDE 2011's eval split (with its own per-file species
labels) would directly show "the method generalises beyond Watkins
Best-of cuts". This is the most credible scientific use of DCLDE 2011
for this thesis.

### C. Pretraining / method validation

**Yes, especially for contour-matching validation.**

DCLDE 2011's whistle contour annotations are exactly the ground-truth
our template-matching feature pipeline emulates. We could:

- Compare our `template_match_features_batch` similarity output against
  ground-truth contours on the same audio (precision / recall of contour
  retrieval).
- Use the dev contour set to *learn* discriminative templates (instead
  of greedy selection on raw spectrograms), then apply them to Watkins.
- This is **method-validation evidence**, not an accuracy lift on the
  Watkins 8-class benchmark.

## Estimated integration cost

- Metadata + README + 86-file annotated subset's annotation files:
  small (a few MB).
- Annotated audio subset: estimated 10–80 GB (66+20 files at
  high-sample-rate). Single files in the dev/eval folders look like
  ~100 MB–1 GB each based on typical HARP-style recording chunks.
- A *scoped* follow-up pack should: (a) download only the annotated
  audio + annotation pairs for the 3 overlap species, (b) cut to 4-s
  clips around contour centroids, (c) build the candidate manifest.
  Estimated bandwidth: 5–20 GB; estimated wall-clock for a complete
  download + cut: 2–6 hours.

## Recommended next steps (if chosen)

1. **Download only the dev+eval subset for the 3 overlap species**
   (spinner, common, melon-headed) via `gsutil rsync` against the
   public bucket — bandwidth-bounded.
2. Parse `.ann` files with `silbidopy` (Python) — small dependency.
3. Cut each annotated file into 4-s windows around contour-occupied
   regions; label each clip with the file's species.
4. Waveform-hash dedup against existing HF mirror (none expected; data
   is from different geographies and hydrophones).
5. Append to a candidate manifest
   `data/manifest_dclde2011_candidates.yaml` and a parallel split
   `seed_20260515_dclde2011_candidates.csv`.
6. Re-run `primary_template_gbdt_ensemble_equal` on the expanded
   manifest, with the locked baseline + champion untouched on the
   original split.

## Verdict

DCLDE 2011 is the **clear leader** among alternative datasets for both
outcomes A (supplement, for 3 species) and B (second benchmark, all 7
eval species). The 0.93 target is **plausible but not guaranteed**:
the three lifted species are exactly the ones the gap analysis flagged
as bottlenecks (white_sided_dolphin is not lifted, however — it
remains the structural floor at n=55 on Watkins).
