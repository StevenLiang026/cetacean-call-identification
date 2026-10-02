# DCLDE 2011 remote inventory (2026-05-17 10:50)

## Source

`gs://noaa-passive-bioacoustic/dclde/2011/dclde_2011/`
HTTP-accessible at `https://storage.googleapis.com/noaa-passive-bioacoustic/<key>`
(anonymous, no auth required).

## Top-level structure

| Path | Purpose | Notes |
|---|---|---|
| `development/` | Training/dev split, 4 species (folder-named) | per-file species labels via folder name |
| `evaluation/` | Held-out eval split, 7 species (scientific names) | official train/eval boundary |
| `annotations2025/` | 2025 re-issue annotations | `.ann` binary contour files |
| `docs/` | README + Overview + Acknowledgements | small markdown |
| `software/` | Reference tooling | not needed for this pack |

## Per-overlap-species file inventory

### dev/ (~36 GB total across 3 overlap species)

| Folder | Files | Total size | WAVs | ANNs |
|---|---:|---|---:|---:|
| `development/spinner/` | 60 | **5.18 GB** | 54 (4.6–230 MB each) | 6 (24.3 MB total) |
| `development/common/` | 60 | **5.35 GB** | 45 | 15 (58.9 MB total) |
| `development/melon-headed/` | 100 | **24.3 GB** | varied (897 KB–293 MB) | varied (1.8–8.6 MB each) |

Recordings are 2006–2007 from Palmyra Atoll and the Southern California
Bight, mostly 192–480 kHz, 16/24-bit, in WAV format.

### eval/ (~1.4 GB total across 4 overlap-relevant species)

| Folder | Files | Total size | WAVs | ANNs |
|---|---:|---|---:|---:|
| `evaluation/stenellalongirostrislongirostris/` | 7 | **453.7 MB** | 4 | 3 |
| `evaluation/delphinus_delphis/` | 7 | **208.6 MB** | 4 | 3 |
| `evaluation/delphinus_capensis/` | 6 | **230 MB** | 3 | 3 |
| `evaluation/peponocephala_electra/` | 10 | **540.8 MB** | 5 | 4 + 1 xls + 1 doc |

## Download plan (scoped within the 25 GB pack budget)

The full dev/ for the 3 overlap species is **~35 GB → exceeds the
budget**. The plan therefore:

- **Download all eval/ files** for the 4 overlap-relevant species
  (spinner, *D. delphis*, *D. capensis*, melon-headed): ~1.4 GB.
  These are the official held-out split and are small.
- **Download a representative sample of dev/ files** — top 5 WAV
  files (by size, largest first) per species + all small `.ann`
  files. Estimated: ~3–4 GB.

Approximate total: **~5 GB** — comfortably under the 25 GB cap.

This conservative scoping still gives us:
- 12+ eval files for the DCLDE 2011 second-benchmark.
- 15 dev files (5 per overlap species) for Watkins+DCLDE candidate
  supplement.

A future scoped pack can extend the dev/ download if the first-round
candidate metric is encouraging.

## Annotation format note

The `.ann` files are binary whistle-contour annotations (per
`outputs/reports/dclde2011_probe.md`). The Python reference tool
`silbidopy` is **not on PyPI** and the GitHub install was blocked by
this session's autonomous classifier. As a result, the clip-extraction
stage of this pack uses **per-file species labels (folder name) + an
energy-based 4-s sliding-window cut** rather than per-contour
boundaries. This is a coarser annotation than the `.ann` files would
provide, but does not require third-party binary parsing.

## Citation (carried forward in every downstream report)

> Roch, M.A., Barkley, Y., Zhang, X., Soldevilla, M.S.,
> Baumann-Pickering, S., Hildebrand, J.A. (2025). *DCLDE 2011
> Conference Data*. NOAA NCEI.

## Companion CSV

See `outputs/metrics/dclde2011_remote_files.csv` for the explicit
per-file download manifest.
