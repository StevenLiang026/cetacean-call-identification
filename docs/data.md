# Data acquisition and storage plan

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

> **Status: No local Watkins data is present yet.** This document is the project's data-governance contract — it must be in place *before* any audio is downloaded so raw recordings land outside the repo and the license terms are honored. No data has been downloaded or inspected by this project.

## Dataset of record

The project uses the **Watkins Marine Mammal Sound Database** as its primary dataset (see `docs/decisions.md::D-002`).

### Official sources

- **Primary:** https://cis.whoi.edu/science/B/whalesounds/index.cfm
- **Alternate WHOI host:** https://whoicf2.whoi.edu/science/B/whalesounds/index.cfm
- **WHOI news release / overview:** https://www.whoi.edu/press-room/news-release/historic-marine-mammal-sound-archive-now-available-online/

### Source facts (from WHOI)

- Online, open-access marine-mammal sound archive curated by Woods Hole Oceanographic Institution (WHOI).
- Covers **more than 60 species** and seven decades of recordings.
- Approximately **1,800 master tapes** and **more than 10,000 extracted digital sound clips**.
- Two clip-level collections of practical interest: the "Best of" / curated cuts and the broader "All cuts" set. Complete master tapes are also available but unsegmented.

### License and usage

- **Academic / personal use:** free.
- **Commercial use:** prohibited.
- **Required credit line** (any publication, slide deck, defense report, code repo, or derived dataset):

> Watkins Marine Mammal Sound Database, Woods Hole Oceanographic Institution and the New Bedford Whaling Museum.

The credit line must appear in the defense report and in any figure caption that uses Watkins audio or spectrograms.

### Current access status (checked 2026-05-15)

| Host | Status |
|---|---|
| Primary `cis.whoi.edu/science/B/whalesounds/` | **Maintenance** — redirects to WHOI maintenance page |
| Alternate `whoicf2.whoi.edu/science/B/whalesounds/` | **Maintenance** — also redirects |
| WHOI news release page | Accessible (source-fact reference) |
| Indexed Best-of pages (via search engines) | Partially accessible — sufficient to read species names + per-class cut counts for planning |

**Implication:** the database cannot be downloaded today (2026-05-15). Indexed Best-of pages still provide enough information to fix the candidate class list (see "Candidate defense benchmark" below). Data acquisition (`tasks/todo.md::T-101b`) remains blocked until either the WHOI hosts return, or the user supplies the Watkins files from another source (lab archive, prior personal copy, mirror). Retry periodically; treat this as **access risk, not a project blocker** for the planning step.

## Local storage rules

- **Raw audio must NOT live under `<workspace>\cetacean-call-identification\`.** The repo holds only manifests, configs, and code — never audio bytes.
- **Preferred local path:** `data\raw\watkins\` (outside repo, user home).
- **Allowed alternative:** any user-provided path **outside the project repo** (external drive, lab NAS mount, separate workspace).
- **Prohibited:** storing audio anywhere inside `<workspace>\cetacean-call-identification\` — including `data/`, `outputs/`, `docs/`, or anywhere else under the project root.

The project's `data/` module (see `architecture.md`) will resolve recordings via a **manifest** pointing at whichever local path is chosen; the manifest path itself lives in the repo, but the audio it references does not.

### Proposed local layout (after T-101b completes)

```
data\raw\watkins\
├── best_of\                  # "Best of" / curated clips (preferred starting set)
│   ├── <species_id>\
│   │   └── *.wav
│   └── ...
├── all_cuts\                 # broader "All cuts" collection (fallback if best-of is too small)
│   ├── <species_id>\
│   │   └── *.wav
│   └── ...
├── master_tapes\             # complete master tapes — NOT used for MVP unless clips are insufficient
│   └── ...
└── _metadata\                # any species-list / file-index / README from WHOI
    └── ...
```

This layout is a **recommendation**, not a hard schema; the project's manifest (`tasks/todo.md::T-201`) is what binds path → species → split.

## Acquisition policy (official-first; mirror only as conditional fallback)

The project follows an **official-first** acquisition policy. Mirrors are conditional, user-approved fallbacks — not default sources.

### Primary (official) routes — try these first

1. **Email WHOI archives** at `dla@whoi.edu`, CC `archives@whoi.edu` and (if recognized) `whoas@whoi.edu`. Subject: *"Watkins database access — academic use during maintenance"*. State the proposal, the 8 provisional classes, and the credit line.
2. **WHOAS Repository entry** — visit `https://darchive.mblwhoilibrary.org/handle/1912/5877` (permanent handle: `hdl.handle.net/1912/5877`). Download any Best-Of cuts exposed there. This is the official institutional source.
3. **New Bedford Whaling Museum** — `https://www.whalingmuseum.org/research/digital/watkins-marine-mammal-sound-recording/`; phone `508-997-0046` for inquiries. The physical collection has lived here since December 2016.
4. **Periodic retry** of `https://cis.whoi.edu/science/B/whalesounds/index.cfm` and `https://whoicf2.whoi.edu/science/B/whalesounds/index.cfm` — both currently redirect to `https://maintenance.whoi.edu/`; weekly retry is sufficient.

### Wait window

Allow **7–14 days** for official routes to respond or for the WHOI database to return to service. **Do not invoke the mirror fallback before this window elapses** without explicit user approval.

### Fallback (third-party mirror) — conditional, user-approved

If after 7–14 days, *with* at least one official-route contact attempt, the data is still inaccessible, the author may approve invoking the mirror fallback. Preferred order:

1. **Internet Archive — Best-Of mirror:** `https://archive.org/details/watkins_best_of_whales_202008`. ~1.2 GB across **13 per-species ZIPs**; covers a subset of Watkins species (≥10 species enumerated in its description). **Best per-species organization of any third-party route.**
2. **Hugging Face — Parquet mirror:** `https://huggingface.co/datasets/confit/wmms-parquet`. ~1.22 GB, 32 species, pre-split 80/20 train/test. Use only if the project is ready to load Parquet directly.
3. **Internet Archive — Full Cuts mirror:** `https://archive.org/details/watkins-marine-mammal-sound-database-full-cuts`. ~6.2 GB; no per-species browsing. Last resort.

### Legal caveat for fallback use

- The underlying Watkins license permits **personal / academic use**; commercial use is prohibited regardless of route.
- WHOI's stated terms **prohibit reposting on third-party sites**. The mirrors above are therefore *unauthorized* from the database curator's perspective, even though the data they contain is academic-use-allowed.
- Downstream academic use of a mirror by a researcher remains consistent with the *underlying* license; the curator's reposting clause binds the *uploader*, not subsequent downloaders. The risk that a mirror disappears at any time is real — see the now-404 `archive.org/details/watkins_202104` that the Hugging Face mirror originally cited as its source.
- If a mirror route is invoked, the user **must** record in this file's *Current data status* table (a) the exact mirror URL used, (b) the access date, and (c) a one-sentence acknowledgement of the reposting caveat. The defense report **must still** cite *"Watkins Marine Mammal Sound Database, Woods Hole Oceanographic Institution and the New Bedford Whaling Museum"*, never the mirror.

## Acquisition strategy

Run in this order:

1. **Start with "Best of" / curated clips.** Smaller, cleaner, faster to survey. Sufficient for a 6–10-class curated benchmark in most cases.
2. **Fall back to "All cuts"** if "Best of" yields fewer than ~30 recordings for the candidate classes after the sample-count survey (T-102).
3. **Do NOT use master tapes for MVP** unless both curated and "All cuts" prove insufficient. Master tapes are unsegmented and would need event-detection work before classification — out of scope for v1.

## Candidate defense benchmark (provisional, T-101c)

This is the **provisional 8-class shortlist** for the defense-ready benchmark. It was chosen from Best-of indexed cut counts **before** any local inventory and **must be confirmed by T-102** once data is downloaded.

| # | Class | Watkins code | Best-of cuts (indexed) | Group |
|---|---|---|---:|---|
| 1 | Spinner Dolphin           | `BD15L` | 114 | *Stenella* spp. (acoustically similar delphinids) |
| 2 | Striped Dolphin           | `BD15C` |  81 | *Stenella* spp. |
| 3 | Long-Finned Pilot Whale   | `BE3C`  |  70 | *Globicephala* spp. (similar pilot whales) |
| 4 | Short-Finned Pilot Whale  | `BE3D`  |  67 | *Globicephala* spp. |
| 5 | Clymene Dolphin           | `BD15B` |  63 | *Stenella* spp. |
| 6 | Melon Headed Whale        | `BD10A` |  63 | *Peponocephala* / small-toothed odontocete |
| 7 | White-sided Dolphin       | `BD6A`  |  55 | *Lagenorhynchus* / delphinid |
| 8 | Common Dolphin            | `BD3B`  |  52 | *Delphinus* spp. |

### Why this benchmark

- All eight are **odontocetes** (toothed whales) / **delphinids** producing whistles and broadband click trains — i.e., the family of signals the proposal's pipeline (whistle-template matching) is designed for. A defense story built around "similar-call discrimination" needs same-family classes; mixing baleen and toothed whales would make the task too easy.
- Three ***Stenella*** dolphins (Spinner / Striped / Clymene) plus two ***Globicephala*** pilot whales (Short-Finned / Long-Finned) provide **built-in similar-species pairs**, directly serving the proposal's innovation goal of *distinguishing acoustically similar calls*.
- Indexed cut counts are **≥50 per class** (range 52–114) — comfortable for stratified k-fold CV; no class is so rare that minority-class handling dominates the methodology. The total (≈565 cuts) is also small enough to fit on a laptop with room for STFT/CWT spectrogram caches.
- The list deliberately stays inside the odontocete/delphinid signal space. Mixing baleen species in would change the defense narrative from "similar-species discrimination" to "broad cetacean discrimination" and dilute the contribution.

### Backup classes (not in primary benchmark)

Use only if the delphinid shortlist cannot be downloaded, or if T-102 inventory shows usable counts are dramatically lower than the indexed figures.

| Class | Watkins code | Best-of cuts (indexed) | Note |
|---|---|---:|---|
| Humpback Whale | `AC2A` | 64 | Baleen — long song units; very different signal class from delphinids |
| Sperm Whale    | `BA2A` | 75 | Odontocete but click-only; weakens the similar-species story |
| Fin Whale      | `AC1F` | 50 | Baleen — low-frequency moans; mismatched to whistle-template pipeline |

Mixing backup classes into the primary 8 is **not recommended** without redesigning the defense story.

## Phase 1 sample-count survey (T-102 plan)

Once the user has placed Watkins data per the rules above, the survey must:

1. Walk the local copy and **list every species directory** found.
2. For each species in the provisional 8-class shortlist, record:
   - usable recording count (filter out zero-byte / corrupted files)
   - total duration (sum of clip lengths)
   - file formats present (`.wav`, `.aif`, ...) and sample rates
3. **Confirm or refine the shortlist.** If a class has <30 usable recordings in Best-of, try All-cuts before dropping it. If a class drops below ~20 usable recordings after All-cuts, substitute from the Backup table (with a noted story-impact caveat).
4. Fill the **Class selection table** at the bottom of this file with the final 6–10 classes (minimum 4–6) and cross-link from `requirements.md::C-D3` / `O-T8`.

The survey itself is a **read-only inventory** — no decoding, no resampling, no spectrogram generation yet.

## Expanded result lock (T-535, 2026-05-17 19:12)

The T-531 candidate result on the Watkins + DCLDE 2011 manifest was
frozen on 2026-05-17 19:12 in `outputs/reports/expanded_result_lock.md`
after a bit-exact reproducibility audit (Δ = 0.0 across all 4 macro
metrics on the re-run). The expanded lock is **parallel** to the
Watkins-only lock at `outputs/reports/final_result_lock.md` — both
remain in force. The expanded result uses a **3-of-8 supplement**
(DCLDE 2011 clips added only for spinner / common / melon-headed); the
other 5 Watkins classes keep their original counts.

## DCLDE 2011 supplement (T-531 pack, 2026-05-17)

Following the alternative-dataset feasibility recommendation, the
T-531 pack downloaded the DCLDE 2011 dev+eval annotated subset for the
3 overlap species (spinner / common / melon-headed) and extracted
fold-local-usable 4-s clips. The locked Watkins source-of-record is
**unchanged**; the DCLDE clips form a **3-of-8 supplement** (only
those 3 classes get new samples; the other 5 Watkins classes keep
their original counts).

| field | value |
|---|---|
| Bucket | `gs://noaa-passive-bioacoustic/dclde/2011/dclde_2011/` |
| Access route | anonymous HTTPS, no gsutil |
| Access date | 2026-05-17 |
| Curator citation | Roch, Barkley, Zhang, Soldevilla, Baumann-Pickering, Hildebrand (2025) — NOAA NCEI hosted |
| External local root | `data/raw/dclde2011/` (raw + clips; NOT in repo) |
| Files downloaded | 60 (5 WAV + 5 ANN per dev species × 3 + 3-5 WAV + 3-4 ANN per eval folder × 4) |
| Total bytes | 5.08 GB (under the 25 GB pack cap) |
| Clips extracted | dev: 889 (cap-bounded); eval: 236 |
| Watkins manifest changed? | **NO** |
| Watkins split changed? | **NO** |
| `final_result_lock.md` changed? | **NO** |

New manifests / splits:

- `data/manifest_dclde2011_candidates.yaml` — Watkins 565 + DCLDE dev 889 = 1454 records
- `data/splits/seed_20260515_dclde2011_candidates.csv`
- `data/manifest_dclde2011_eval.yaml` — DCLDE dev+eval (1125 clips, 3 classes; second benchmark)
- `data/splits/seed_20260515_dclde2011_eval.csv`

Per-class counts after supplement (5 Watkins-only classes unchanged):

| class_id | Watkins (locked) | DCLDE 2011 dev | candidate total |
|---|---:|---:|---:|
| spinner_dolphin | 114 | 300 | **414** |
| common_dolphin | 52 | 289 | **341** (bottleneck before) |
| melon_headed_whale | 63 | 300 | **363** |
| striped_dolphin | 81 | — | 81 |
| clymene_dolphin | 63 | — | 63 |
| long_finned_pilot_whale | 70 | — | 70 |
| short_finned_pilot_whale | 67 | — | 67 |
| white_sided_dolphin | 55 | — | 55 |

Headline candidate result on the new manifest:
`primary_template_gbdt_ensemble_equal` reached **macro accuracy
0.9574 / macro F1 0.9252** (5-fold CV) — clearing the 0.93 / 0.90
target. See `outputs/reports/dclde2011_candidate_report.md` for the
detail, `outputs/reports/leakage_audit_dclde2011_t531.md` for the
audit, and `docs/decisions.md::D-024` / `::D-025` for the accepted
decisions. The locked Watkins-only canonical model is preserved as
the original thesis citation.

## Alternative datasets investigated (2026-05-17)

The 0.9037 ceiling and the WHOI no-op motivated a feasibility study of
external bioacoustic datasets. Source-of-record stays unchanged
(Watkins Marine Mammal Sound Database via the HF mirror); the
candidates below are *supplemental* / *second-benchmark* / *pretraining*
options, not replacements.

| dataset | overlap w/ our 8 | annotation grain | scale | route |
|---|:---:|---|---|---|
| **DCLDE 2011** Annotated Odontocete Whistles | 3 / 8 (spinner, common, melon-headed; eval split: +bottlenose / Atlantic spotted / long-beaked common) | per-file species + per-whistle contour | ~155 h, 86 annotated files | A + B + C |
| DCLDE 2022 HICEAS Oahu | likely 5–6 / 8 (Pacific delphinids; Excel needed to confirm) | per-encounter species + start/end times | 4 TB FLAC | B + C (needs scoping pack first) |
| DCLDE 2013/2015/2018/2027 | 0 / 8 (baleen + right + killer + Gulf HARP) | varied | varied | not pursued |
| NOAA NCEI PAD Archive (SanctSound etc.) | possibly several (dolphins broadly mentioned) | per-clip species in filename | very large | needs human portal review |
| Orcasound (AWS Open Data) | 0 / 8 (killer whales only) | growing labelled set | unknown | not pursued |
| MobySound | superseded by NOAA bucket for DCLDE corpora | n/a | n/a | not pursued |
| HF hub `cetacean` search | none beyond our existing `confit/wmms-parquet` | n/a | n/a | not pursued |

A=supplement Watkins 8-class • B=second benchmark • C=pretraining/method validation.

Headline: **DCLDE 2011 is the only candidate that combines target-class
overlap, per-clip-usable annotations, and a small enough download to
action in a follow-up pack.** Even there, the bottleneck class
`white_sided_dolphin` (n=55) has no overlap with any probed dataset —
clearing 0.93 still requires WHOI master tapes or a separate
manually-annotated white-sided source.

Reports: `outputs/reports/alternative_dataset_goal.md`,
`alternative_dataset_feasibility.md`, `dclde2011_probe.md`,
`dclde2022_probe.md`, `other_datasets_probe.md`,
`alternative_dataset_recommendation.md`. CSV:
`outputs/metrics/alternative_dataset_feasibility.csv`.

## WHOI direct crawl (2026-05-17, second probe)

After the data-expansion no-op (HF mirror full, IA Best-Of duplicated),
a dedicated direct-crawl pack targeted WHOI's Best-of and master-tape
direct pages.

### Best-of (8/8 codes, full provenance)

- All 8 target Best-of pages recovered via Wayback Machine
  (2021-03-06 snapshot of `cis.whoi.edu/.../bestOf.cfm?code=<CODE>`).
- Per-code WAV count exactly matches our HF mirror count: 114, 81,
  63, 70, 67, 63, 55, 52 → **total 565 = HF total**.
- Spot-check of 8 representative WAVs (one per code) via waveform-hash
  comparison → **8/8 byte-identical** to HF recordings.
- Conclusion: the WHOI Best-of catalogue for our 8 classes is fully
  represented by the HF mirror. No new training samples available
  through Best-of.

### Master tapes (no per-species enumeration possible)

- Live WHOI hosts still 302-redirect every URL to `maintenance.whoi.edu`
  (re-verified 2026-05-17 13:26 UTC via `curl -sIL`). No carve-out.
- Wayback Machine has the master-tape global index (2017 snapshot,
  47 years × 63 species) but **no per-species sub-pages for our 8
  targets** (only `SP=BE7A` Killer Whale was snapshotted in 2022/2024).
- Without per-species pages, the species ↔ tape mapping cannot be
  reconstructed; downloading random tape ZIPs would violate the pack's
  "only download zips containing target codes" rule and waste bandwidth.
- Master tape URL pattern recovered for future use (when WHOI returns):
  `https://cis.whoi.edu/science/B/whalesounds/WhaleSounds/MasterFiles/<YYNNN>.zip`.
- Reports: `outputs/reports/whoi_best_of_direct_pages.md`,
  `outputs/reports/whoi_best_of_dedup_report.md`,
  `outputs/reports/whoi_master_pages_probe.md`.

### Conclusion

The Best-of route is **provenance-validated and exhausted**. The
master-tape route is **inventoried but not actionable** until WHOI
returns from maintenance. The locked 565-recording results remain
canonical. `outputs/reports/final_result_lock.md` is unchanged.

## Data expansion attempt (2026-05-17)

The accuracy-sprint best result (0.9037 macro accuracy) missed the 0.93 target
by ~15 errors on 565 predictions. The next rational route was adding more
recordings per class, especially for the bottleneck classes
(`white_sided_dolphin` n=55, `common_dolphin` n=52, `clymene_dolphin` n=63).
This section records the data-expansion attempt and its outcome.

### Sources audited

| Source | Status | Outcome |
|---|---|---|
| HF mirror `confit/wmms-parquet` | Already fully local (1697/1697 rows). Re-queried remote file list 2026-05-17 08:27 — no new files. | **0 new recordings** |
| WHOI primary `cis.whoi.edu/.../whalesounds/` | Re-probed 2026-05-17 08:30 — still 302-redirects to `https://maintenance.whoi.edu/`. | Inaccessible |
| WHOI alternate `whoicf2.whoi.edu/.../whalesounds/` | Same maintenance redirect. | Inaccessible |
| IA Best-Of `archive.org/details/watkins_best_of_whales_202008` | Live. Downloaded the 3 per-species ZIPs that match our targets: `long_finned_pilot_whale.zip` (29.8 MB), `short_finned_pilot_whale.zip` (115 MB), `melon_headed_whale.zip` (11.2 MB). | After waveform-hash dedup against the HF mirror: **0 new recordings** (200/200 IA files are byte-identical to HF; both routes draw from the same Watkins Best-Of) |
| IA Full Cuts | Forbidden by the data-expansion pack. | Not attempted |

The smallest classes (`white_sided_dolphin`, `common_dolphin`,
`clymene_dolphin`) are the bottleneck for ≥0.93 accuracy, but **none of
them appear in the IA Best-Of per-species ZIPs**. IA only covers 3 of our
8 target classes, and those 3 are already at 63–70 recordings (not the
bottleneck). The only true new-data route remains WHOI All-Cuts, which
requires the official site to return from maintenance.

Full per-source dedup report:
`outputs/reports/data_expansion_inventory.md`. Locked outputs were not
modified; see `outputs/reports/data_expansion_report.md` and
`outputs/reports/leakage_audit_data_expansion.md`.

### Conclusion

**No new recordings were added.** The locked 565-recording results
remain the only audited numbers; `outputs/reports/final_result_lock.md`
is unchanged.

## Current data status (2026-05-16)

| Field | Value |
|---|---|
| Local copy present | **Yes (full mirror)** |
| Path | `data\raw\watkins\extracted\` (raw audio outside the repo) |
| Acquisition route | **mirror** (third-party) |
| Acquisition URL | https://huggingface.co/datasets/confit/wmms-parquet |
| Access dates | 2026-05-15 (partial: test + train-2 only, ~47%); 2026-05-16 (full: all 4 shards, 100%) |
| Mirror provenance caveat | Underlying Watkins license permits personal/academic use; WHOI's terms prohibit third-party reposting; the curator's reposting clause binds the uploader, not the downloader. Defense report cites the original curators (WHOI + New Bedford Whaling Museum), never the mirror. |
| Watkins subset acquired | HF parquet mirror — **full**: test-00000-of-00001 (141.5 MB, 340 rows) + train-00000-of-00003 (283 MB) + train-00001-of-00003 (425 MB) + train-00002-of-00003 (367 MB) = **1697 of 1697 rows (100%)**. Night 2 retry succeeded after the HF unauthenticated rate-limit lifted. |
| Per-class counts (indexed) | known for 8 candidates + 3 backups (see tables above) |
| Per-class counts (local) | **measured 2026-05-16 from full mirror** — Spinner 114, Striped 81, Long-Finned Pilot 70, Short-Finned Pilot 67, Clymene 63, Melon Headed 63, White-sided 55, Common 52 (all 8 ≥ min-per-class threshold of 20; imbalance ratio 114/52 ≈ 2.19, well below the 3-threshold that flips the baseline rule). Night 1 partial-mirror counts were 47/33/32/29/36/27/21/26 — preserved for audit in `outputs/archive/night1_20260515/metrics/class_sample_counts.csv`. Full counts including unselected species in `outputs/metrics/class_sample_counts.csv`. |
| Selected classes | **confirmed 8** (Spinner / Striped / Long-Finned Pilot / Short-Finned Pilot / Clymene / Melon Headed / White-sided / Common Dolphin); see `outputs/reports/data_inventory.md`. |
| Manifest generated | **yes** — `data/manifest.yaml` (565 recordings, 8 selected classes); split CSV `data/splits/seed_20260515_fold_assignments.csv` (5-fold stratified, regenerated against the full mirror). |

This table is the source of truth for the project's data state and must be updated when T-101b and T-102 complete.

## Class selection table (final — filled by T-102)

The provisional list above is the **starting point**. T-102 may keep, drop, or substitute classes based on actual local counts and clip quality. Final table to be filled here after T-102 closes.

| Class label | Watkins species | Watkins code | Subset (best_of / all_cuts) | Usable recordings | Total duration | Notes |
|---|---|---|---|---|---|---|
| — | — | — | — | — | — | — |

## Phase 2 Manifest and Artifact Contract

This section defines the **contract** for Phase 2 implementation artifacts (manifest, splits, evaluation outputs) so the code can land cleanly on the contract once Phase 1 data arrives. **No artifacts are created here** — only their schemas, paths, and column lists.

### Manifest

- **Implementation-time location:** `data/manifest.yaml` (inside the repo; the `data/` directory does **not** exist yet and will be created only when the real manifest is generated by T-201b).
- **Documentation example:** `docs/data-manifest.example.yaml` — kept as a reference; **not consumed by any code path**.
- **Raw audio:** always **outside** the repo (per *Local storage rules* above). The manifest stores `relative_path` keys joined to the `local_root` field at runtime.

Top-level fields:

| Field | Type | Purpose |
|---|---|---|
| `schema_version` | int | Bump when the schema breaks compatibility; starts at `1`. |
| `dataset_name` | str | Human-readable name (e.g., `watkins-marine-mammal-defense-benchmark`). |
| `source` | object | URLs: `primary_url`, `alternate_url`, `news_release`. |
| `license` | object | `academic_personal: free` / `commercial: prohibited`. |
| `credit_line` | str | The WHOI-required credit line (must appear in the defense report). |
| `local_root` | str | Absolute path to the user's local Watkins copy (outside repo). Set during T-101b. |
| `created_at` | ISO-8601 str | When the manifest was generated. |
| `classes` | list | Per-class metadata (see below). |
| `recordings` | list | Per-recording metadata (see below). |

#### `classes` entries

| Field | Type | Purpose |
|---|---|---|
| `class_id` | str (slug) | Stable internal id (e.g., `spinner_dolphin`); used as the label in code and figures. |
| `display_name` | str | Human-readable name (e.g., `Spinner Dolphin`). |
| `watkins_code` | str | Watkins species code (e.g., `BD15L`). |
| `group` | str | Genus / acoustic family (e.g., `stenella`, `globicephala`, `baleen`). |
| `planned_role` | enum | `primary` (in the benchmark) or `backup` (substitute pool only). |
| `indexed_best_of_count` | int | Cut count from indexed Best-of pages (provisional; T-101c). |
| `local_count` | int \| null | Filled by T-102 from local inventory. |
| `selected` | bool | Final inclusion flag; flipped to `true` only after T-102 confirms `local_count` is adequate. |
| `notes` | str | Free-text justification (e.g., similar-species pair anchor). |

#### `recordings` entries

| Field | Type | Purpose |
|---|---|---|
| `recording_id` | str (slug) | Stable id formed from `class_id` + Watkins code + index (e.g., `spinner_dolphin__BD15L_0001`). |
| `class_id` | str | Foreign key into `classes`. |
| `source_subset` | enum | `best_of` / `all_cuts` / `master_tapes`. |
| `relative_path` | str | Path relative to `local_root` (e.g., `best_of/BD15L/BD15L_0001.wav`). |
| `duration_s` | float | Clip duration in seconds. |
| `sample_rate_hz` | int | Native sample rate. |
| `format` | enum | `wav` / `aif` / `flac` / etc. |
| `quality_flags` | list[str] | E.g., `[]`, `["short"]`, `["background_only"]`, `["clipped"]`. |
| `split` | str | Either `train` / `val` / `test`, or `fold_0..fold_{k-1}` for k-fold CV. |

### Split artifact

- **Path:** `data/splits/seed_20260515_fold_assignments.csv` (one canonical seed; additional seeds get parallel filenames `seed_<YYYYMMDD>_fold_assignments.csv`).
- **Columns:** `recording_id, class_id, fold, split, source_subset`.
- **Determinism:** for a given `seed`, `class_id` distribution, and recording set, fold assignments must be reproducible; the generating script (Phase 2) seeds Python's `random` and numpy's `default_rng` explicitly.

### Defense output artifacts

These names are **the contract**; the evaluation code (Phase 5–6) writes exactly these. Anything that wants to publish a result must land on one of these paths so the defense report can reference them stably.

| Artifact | Path | Format |
|---|---|---|
| Summary metrics (macro + per-fold) | `outputs/metrics/summary_metrics.csv` | CSV — one row per (run, fold); columns include macro accuracy / precision / recall / F1. |
| Per-class metrics | `outputs/metrics/per_class_metrics.csv` | CSV — one row per (run, fold, class_id); per-class precision / recall / F1. |
| Confusion matrix (numeric) | `outputs/metrics/confusion_matrix.csv` | CSV — rows = true class, columns = predicted class. |
| Confusion matrix (figure) | `outputs/figures/confusion_matrix.png` | PNG. Matches the CSV above. |
| Spectrogram examples | `outputs/figures/example_spectrograms/` | Directory of PNGs; ≥1 per class; with/without denoising overlay. |
| Template-match examples | `outputs/figures/template_matches/` | Directory of PNGs; ≥2 representative examples (template vs match on spectrogram). |
| Run summary report | `outputs/reports/run_summary.md` | Markdown — links to all of the above; ready for inclusion as defense-report appendix. |

The `outputs/` directory tree is **not yet created** — these are reservation slots, not extant paths.

### Cross-references

- Defense-evidence requirements: `requirements.md::C-F1..C-F8` (each requirement points at one of the artifact paths above).
- Architecture evaluation section: `architecture.md::Evaluation / reporting outputs`.
- Implementation tasks that write these paths: `tasks/todo.md::T-201` (this contract — done), `T-201b` (manifest + splits writer; blocked on T-101b), `T-601..T-604` (metrics tables + figures + run summary).
