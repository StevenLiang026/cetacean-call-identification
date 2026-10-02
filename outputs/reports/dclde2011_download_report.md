# DCLDE 2011 download report (2026-05-17)

## Summary

- **60 files downloaded, 5.08 GB total** — well under the 25 GB cap.
- Anonymous HTTPS via `https://storage.googleapis.com/noaa-passive-bioacoustic/<key>`
  (no gsutil / no Google credentials needed).
- All audio + annotation files stay external at
  `data/raw/dclde2011/raw/`; nothing in the project repo.
- Per-file inventory: `outputs/metrics/dclde2011_remote_files.csv`.

## Breakdown

| split | species (folder) | project class | files | bytes |
|---|---|---|---:|---:|
| development | spinner | spinner_dolphin | 5 WAV + 5 .ann | 1.1 GB |
| development | common | common_dolphin | 5 WAV + 5 .ann | 1.3 GB |
| development | melon-headed | melon_headed_whale | 5 WAV + 5 .ann | 1.2 GB |
| evaluation | stenellalongirostrislongirostris | spinner_dolphin | 4 WAV + 3 .ann | 416 MB |
| evaluation | delphinus_delphis | common_dolphin | 4 WAV + 3 .ann | 199 MB |
| evaluation | delphinus_capensis | common_dolphin (merged) | 3 WAV + 3 .ann | 165 MB |
| evaluation | peponocephala_electra | melon_headed_whale | 5 WAV + 4 .ann + xls + doc | 516 MB |
| **total** | | | **60** | **5.08 GB** |

## Citation

> Roch, M.A., Barkley, Y., Zhang, X., Soldevilla, M.S.,
> Baumann-Pickering, S., Hildebrand, J.A. (2025). *DCLDE 2011
> Conference Data*. NOAA NCEI hosted at
> `gs://noaa-passive-bioacoustic/dclde/2011/dclde_2011/`.

Cited in every downstream report and inside the candidate manifest's
`credit_line_supplement` field. The locked Watkins citation (WHOI + New
Bedford Whaling Museum) is preserved unchanged.

## Notes

- `silbidopy` was not on PyPI and the GitHub install was blocked by
  the autonomous classifier. The downstream clip-extraction step
  therefore used per-file species labels (folder name) + an
  energy-based 4-s sliding window, **not** the per-whistle `.ann`
  contour boundaries. This is documented in
  `outputs/reports/dclde2011_clip_extraction.md`.
- The `.ann` annotation files are still on disk (~140 MB total) for
  future use if a parser becomes available.
