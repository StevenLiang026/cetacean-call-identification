# DCLDE 2022 deep probe (2026-05-17)

## Source

- Source: HICEAS (Hawaiian Islands Cetacean and Ecosystem Assessment
  Survey) towed-array data, edited + annotated for the 9th
  International Workshop on Detection, Classification, Localization,
  and Density Estimation of Marine Mammals Using Passive Acoustics
  (DCLDE 2022).
- Curator: NOAA Pacific Islands Fisheries Science Center (PIFSC).
- Project page: <https://www.soest.hawaii.edu/ore/dclde/dataset/>
- Bucket: `gs://noaa-passive-bioacoustic/dclde/2022/`
- License: not explicitly declared in any of the small files probed;
  NOAA datasets are typically public-domain US-government works.
- Two deployments visible: `dclde_2022_1705/` and `dclde_2022_1706/`,
  each with `audio/`, `docs/`, `metadata/` subfolders.

## Scale

- Total audio: **~8 TB uncompressed, ~4 TB FLAC-compressed** —
  47 days of towed-array data.
- Per-file size: 181–185 MB FLAC, 15-min recording intervals @
  500 kHz, 16-bit. Each deployment contains thousands of files.
- Annotation: one ~11 KB `DCLDE-2022_<NNNN>-metadata.json` per
  deployment + an Excel detection table
  (`DCLDE2020_DetectionData.xlsx`, ~778 KB) + PAMGuard array
  configuration files (~3 KB each) + a 690 KB Oahu dataset PDF.

## Annotation availability

- The per-deployment JSON probed (`DCLDE-2022_1705-metadata.json`,
  11 KB) contains hardware (HTI-96-min hydrophones, TA-SWFSC
  recorder), geo coordinates (MULTILINESTRING covering 17–31°N,
  152–179°W), deployment dates (2017-08-18 → 2017-12-01), and a
  `Recording Duration: 0` placeholder. **No per-file species labels
  are in the JSON.**
- The species-level detection annotations live in the Excel
  spreadsheet (`DCLDE2020_DetectionData.xlsx`, 778 KB). Sheets include
  "detections", "sightings", "species lookup tables" per an earlier
  WebFetch probe of the project page.
- Per-event "start and end times of acoustic encounters was verified
  during post-processing" — clip boundaries exist at the *encounter*
  level (multi-minute scans), not at the *call* level.

## Species coverage

Per the project page, confirmed species include:

- **False Killer Whale** (`Pseudorca crassidens`)
- **Sperm Whale** (`Physeter macrocephalus`)
- **Beaked Whales** (multiple species, including *Mesoplodon* and
  *Ziphius*)
- **Delphinids (unspecified)** — the page promises "10 or more
  annotated encounters with as many species as possible"

The page does **not** enumerate Spinner / Striped / Clymene / Pilot
whales / Melon-Headed / White-sided / Common Dolphin individually.
Without downloading the 778 KB Excel detection table and decoding it
(beyond what the unattended session could fetch — the file is binary
xlsx), exact overlap with our 8 targets cannot be confirmed in this
pack.

Hawaiian-waters towed-array survey species **should** include several
of our targets:

- Spinner dolphin (BD15L) — abundant in Hawaiian waters
- Striped dolphin (BD15C) — common in tropical Pacific
- Clymene dolphin (BD15B) — unlikely (Atlantic, not Pacific)
- Short-finned pilot whale (BE3D) — present in Hawaiian waters
- Long-finned pilot whale (BE3C) — unlikely (not Pacific)
- Melon-headed whale (BD10A) — present
- White-sided dolphin (BD6A) — Pacific subspecies present
- Common dolphin (BD3B) — present

So **probably 5–6 of our 8 targets are covered**, but the exact list
needs the Excel.

## Annotation granularity

- **Event/encounter level**: yes (start + end time per encounter,
  per-species).
- **Per-clip species labels**: yes, but only at the encounter
  granularity (a multi-minute encounter = N species, not per
  call).
- **Per-call clip boundaries**: no.
- **Echolocation click coding**: by frequency, partial.
- **Whistles / moans**: detected.

This is mid-grained. To use for our 4-s call-clip classification, we
would still need to cut each encounter into per-call windows, with
species inherited from the encounter — risky if encounters are
multi-species.

## Suitability for our three outcomes

### A. Supplement Watkins 8-class

**Possible but expensive.** We would need to:
1. Download the deployment Excel (~1 MB).
2. Identify encounters tagged with one of our 8 species.
3. Download ONLY the FLAC files matching the encounter time-windows
   (matched by file timestamp → encounter time range).
4. Cut each encounter into 4-s clips assuming homogeneous species,
   or use within-encounter detector outputs.
5. Per-clip species inference is fuzzy: an encounter labeled
   "spinner dolphin" may contain other species in the background.

Realistic expansion: hundreds of clips per overlap species, but with
**lower per-clip species purity** than Watkins Best-of (which are
clean isolated calls). Probably useful but not a clean win.

### B. Second benchmark

**Yes — strong candidate at deployment granularity.** A
"detect species at the encounter level on a tropical-Pacific towed
array" task is methodologically distinct from "classify isolated
Watkins Best-of cuts". Same locked discriminative-template + HGBDT
method, retrained per-fold on DCLDE 2022 encounters, would
generalize the method's claim.

Caveat: the 4 TB FLAC download is prohibitive for an autonomous
pack. A scoped follow-up would need to be selective by encounter.

### C. Pretraining / method validation

**Strong** — 4 TB of unlabelled-with-respect-to-call audio is a
high-quality pretraining pool for a learned-template approach
(NMF / dictionary learning / contrastive). Not useful for the
GBDT method directly.

## Estimated integration cost

- **Metadata-only probe**: 1–3 MB (PDF + JSON + Excel). Trivial.
- **Encounter-selective audio download**: 50–500 GB depending on how
  many encounters overlap our targets. **Outside this pack's
  download budget**; requires a follow-up.
- **Full-corpus download**: 4 TB FLAC. Not feasible from autonomous
  packs without dedicated infra.

## Verdict

DCLDE 2022 is a **plausible second benchmark** and a **possible
supplement** but the per-clip species purity is lower than DCLDE
2011's per-whistle contour annotations, and the audio scale (4 TB)
puts it firmly behind DCLDE 2011 for "fastest route to additional
training samples". For *eventual* method-generalisation evidence
(B + C), DCLDE 2022 wins on scale; for *immediate* lift toward
0.93 on Watkins 8-class, DCLDE 2011 wins on cost and label
granularity.

## Recommended next step (if chosen)

Run a scoped follow-up pack that:
1. Downloads the 778 KB detection Excel + 690 KB Oahu PDF for both
   deployments (~3 MB total).
2. Decodes the Excel to enumerate encounters per species; intersects
   with our 8 targets.
3. Identifies the minimum FLAC file set covering those encounters by
   timestamp.
4. Reports estimated download size + recommended scoped download
   plan.
5. **Does not download FLAC** in this pack — that requires another
   scoped pack with the storage / bandwidth budget.
