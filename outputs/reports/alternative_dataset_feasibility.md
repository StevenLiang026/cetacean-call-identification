# Alternative dataset feasibility — investigation table (2026-05-17)

Probed all candidate datasets from the task brief by fetching their pages and the public
NOAA Cloud Storage XML listing API. Companion CSV:
`outputs/metrics/alternative_dataset_feasibility.csv`.

## At-a-glance

| dataset | overlap w/ our 8 | annotation grain | scale | usable now? | route |
|---|:---:|---|---|:---:|---|
| **DCLDE 2011** (NOAA bucket) | **3 / 8** (spinner, common, melon-headed; eval split adds 4 extra species) | per-file species + per-whistle contour | ~155 hr; 86 annotated files | yes (small annotation files; audio in scoped follow-up) | **A + B + C** |
| DCLDE 2022 (HICEAS, NOAA bucket) | likely 5–6 / 8 (Pacific delphinids; Excel needed to confirm) | per-encounter species + start/end times | 8 TB raw / 4 TB FLAC | no (scale) | A + B + C (but 4 TB) |
| DCLDE 2018 (GofMX HARP) | 0 / 8 | none visible | 27 FLAC × ~300 MB | no | C only |
| DCLDE 2027 (Killer / Fin / Right whales) | 0 / 8 | per-clip + DAS + density | small | n/a | C only (single-class) |
| DCLDE 2015 (CINMS HARP) | likely 0 / 8 | HF/LF detector outputs | small | n/a | C |
| DCLDE 2013 (NEFSC SBNMS) | 0 / 8 | unknown | small | n/a | C |
| NOAA NCEI Passive Acoustic Data Archive (SanctSound etc.) | possibly several (dolphins broadly mentioned) | per-clip species in filename | very large | not autonomously (portal needed) | B + C |
| Orcasound AWS Open Data | 0 / 8 (killer whales only) | CC BY-NC-SA 4.0 | unknown | yes (S3 anonymous) | C |
| MobySound | superseded by NOAA bucket for DCLDE corpora | n/a | n/a | unreachable now | n/a |
| Hugging Face hub (`cetacean` search) | none beyond `confit/wmms-parquet` (our existing) | n/a | n/a | n/a | n/a |

Route legend: **A** = supplement Watkins 8-class • **B** = second benchmark •
**C** = pretraining / method validation only

## Detailed per-dataset entries (Stage 1 schema)

For each row of `alternative_dataset_feasibility.csv` the schema is:

`dataset, official_url, curator, license, audio_available, annotation_available,
label_granularity, clip_boundaries, species_overlap_with_our8, total_duration_or_size,
download_size, integration_effort, usable_without_manual_seg, suitable_for_93pct_supplement,
suitable_as_second_benchmark`

### DCLDE 2011 — Annotated Odontocete Whistles

- `dataset` = DCLDE 2011 Conference Data
- `official_url` = <https://storage.googleapis.com/noaa-passive-bioacoustic/dclde/2011/dclde_2011/>
- `curator` = Marie A. Roch et al. (2025 re-issue, NOAA NCEI hosted)
- `license` = US-government public-domain (NOAA bucket convention; not
  explicitly declared in README)
- `audio_available` = yes (FLAC, 192–480 kHz, 16–32 bit)
- `annotation_available` = yes (per-whistle time-frequency contour
  pairs, ~2 ms cadence, binary `.ann` format)
- `label_granularity` = species: per-file (folder name); contour: per-whistle
- `clip_boundaries` = yes (each contour gives whistle start/end times)
- `species_overlap_with_our8` = 3 of 8 (spinner, common, melon-headed); eval
  split adds bottlenose, Atlantic spotted, long-beaked common
- `total_duration_or_size` = ~155 hours total; 66 dev + 20 eval annotated
- `download_size` = 5–20 GB (annotated subset only) — TBD until per-file
  listing
- `integration_effort` = medium (need `silbidopy` to parse `.ann`,
  re-cut to 4-s clips around contours, resample to 22050 Hz, dedup
  against HF)
- `usable_without_manual_seg` = yes (contours give boundaries; species
  given by file path)
- `suitable_for_93pct_supplement` = **plausible** for the 3 overlap
  classes (esp. `common_dolphin` n=52 bottleneck), not guaranteed
- `suitable_as_second_benchmark` = **yes**, 7-species eval split

### DCLDE 2022 — HICEAS Oahu

- `dataset` = HICEAS towed-array data, edited+annotated for DCLDE 2022
- `official_url` = <https://www.soest.hawaii.edu/ore/dclde/dataset/> +
  bucket `gs://noaa-passive-bioacoustic/dclde/2022/`
- `curator` = NOAA Pacific Islands Fisheries Science Center (PIFSC)
- `license` = not explicitly declared; NOAA convention
- `audio_available` = yes (FLAC, 500 kHz, 16-bit, 15-min files
  ~181–185 MB)
- `annotation_available` = yes (Excel detection table 778 KB + per-deployment
  JSON 11 KB; encounters with verified start/end times)
- `label_granularity` = per-encounter (multi-call window) per-species
- `clip_boundaries` = yes (encounter-level) / no (per-call)
- `species_overlap_with_our8` = likely 5–6 (Pacific delphinids); needs
  Excel decode to confirm
- `total_duration_or_size` = 8 TB raw / 4 TB FLAC, 47 days of
  towed-array data
- `download_size` = >50 GB for scoped subset; 4 TB for full corpus
- `integration_effort` = high (need to map encounters → files →
  per-call windows, handle multi-species encounters)
- `usable_without_manual_seg` = partial (encounter-level fine; per-call
  not)
- `suitable_for_93pct_supplement` = possible but messy
- `suitable_as_second_benchmark` = **yes** at encounter level

### DCLDE 2027 — Killer / Fin / Right whales

- `species_overlap_with_our8` = 0 → not useful for our target task

### DCLDE 2018 — Gulf of Mexico HARP

- `species_overlap_with_our8` = 0 → not useful for our target task

### DCLDE 2015 — Channel Islands HARP

- `species_overlap_with_our8` = 0 → not useful for our target task

### DCLDE 2013 — Stellwagen Bank

- `species_overlap_with_our8` = 0 → not useful for our target task

### NOAA NCEI Passive Acoustic Data Archive (SanctSound etc.)

- Per-species filename convention suggests labelled clips exist for
  specific deployments, but discovery is via interactive portal/map
  rather than programmatic API. Requires human-in-loop or a separate
  scoping pack.

### Orcasound — AWS Open Data

- Single species (killer whales) → 0 / 8 overlap; pretraining pool
  only.

### MobySound

- Unreachable in this probe; superseded by NOAA bucket for DCLDE
  data.

### Hugging Face `cetacean` search

- No new candidate datasets surfaced beyond `confit/wmms-parquet`
  (our existing HF mirror source).

## Headline finding

Only **DCLDE 2011** combines all of:
- non-trivial overlap with our 8 classes (3 species, including the
  bottleneck `common_dolphin`)
- per-file species labels + per-whistle contour boundaries
- small enough annotated subset to action in a scoped follow-up pack
  (single-digit GB)
- existing Python tooling (`silbidopy`) for `.ann` parsing

DCLDE 2022 is the runner-up for a clean second benchmark but the 4 TB
download blocks autonomous action.

The full decision and recommended next-pack lives in
`outputs/reports/alternative_dataset_recommendation.md`.
