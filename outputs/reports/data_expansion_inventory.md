# Data expansion inventory (2026-05-17)

- HF mirror extracted dir: `data\raw\watkins\extracted`
- IA Best-Of staging dir: `data\raw\watkins\extracted_v2`
- IA source: `data\raw\watkins\ia_best_of` (3 per-species ZIPs)

## Per-class counts (HF → +IA → expanded)

| class_id | HF count | IA kept | IA dropped (dup) | expanded total |
|---|---:|---:|---:|---:|
| spinner_dolphin | 114 | 0 | 0 | 114 |
| striped_dolphin | 81 | 0 | 0 | 81 |
| long_finned_pilot_whale | 70 | 0 | 70 | 70 |
| short_finned_pilot_whale | 67 | 0 | 67 | 67 |
| clymene_dolphin | 63 | 0 | 0 | 63 |
| melon_headed_whale | 63 | 0 | 63 | 63 |
| white_sided_dolphin | 55 | 0 | 0 | 55 |
| common_dolphin | 52 | 0 | 0 | 52 |
| **total** | **565** | **0** | **200** | **565** |

## Sources NOT available for the other 5 classes

- `spinner_dolphin` — no IA Best-Of ZIP available; WHOI official still in maintenance.
- `striped_dolphin` — no IA Best-Of ZIP available; WHOI official still in maintenance.
- `clymene_dolphin` — no IA Best-Of ZIP available; WHOI official still in maintenance.
- `white_sided_dolphin` — no IA Best-Of ZIP available; WHOI official still in maintenance.
- `common_dolphin` — no IA Best-Of ZIP available; WHOI official still in maintenance.

## Per-file decisions (sample)

First 50 IA files and the dedup decision (`kept_unique`, `duplicate_of_hf`, `decode_failed`):

| ia_filename | class_id | status | hash (prefix) | duration_s |
|---|---|---|---|---:|
| `long_finned_pilot_whale/sound/54024001.wav` | long_finned_pilot_whale | duplicate_of_hf | `4a43d66e4f` | 4.57 |
| `long_finned_pilot_whale/sound/54024002.wav` | long_finned_pilot_whale | duplicate_of_hf | `19246dfbba` | 4.33 |
| `long_finned_pilot_whale/sound/54024003.wav` | long_finned_pilot_whale | duplicate_of_hf | `c81f5ca5e9` | 3.67 |
| `long_finned_pilot_whale/sound/54024004.wav` | long_finned_pilot_whale | duplicate_of_hf | `c58dbb6ce3` | 3.50 |
| `long_finned_pilot_whale/sound/54024005.wav` | long_finned_pilot_whale | duplicate_of_hf | `97da0b8fbf` | 4.49 |
| `long_finned_pilot_whale/sound/54024006.wav` | long_finned_pilot_whale | duplicate_of_hf | `53c63cf9a4` | 52.60 |
| `long_finned_pilot_whale/sound/54024007.wav` | long_finned_pilot_whale | duplicate_of_hf | `863097d8a8` | 41.57 |
| `long_finned_pilot_whale/sound/54024008.wav` | long_finned_pilot_whale | duplicate_of_hf | `dbbcbfee83` | 29.47 |
| `long_finned_pilot_whale/sound/54024009.wav` | long_finned_pilot_whale | duplicate_of_hf | `77d8607381` | 52.14 |
| `long_finned_pilot_whale/sound/5402400A.wav` | long_finned_pilot_whale | duplicate_of_hf | `dbfb454ca1` | 20.56 |
| `long_finned_pilot_whale/sound/5402400B.wav` | long_finned_pilot_whale | duplicate_of_hf | `b6ec3889b7` | 69.98 |
| `long_finned_pilot_whale/sound/5402400C.wav` | long_finned_pilot_whale | duplicate_of_hf | `30ba2afc7d` | 42.45 |
| `long_finned_pilot_whale/sound/7500400U.wav` | long_finned_pilot_whale | duplicate_of_hf | `a92d2c506c` | 0.28 |
| `long_finned_pilot_whale/sound/7500401F.wav` | long_finned_pilot_whale | duplicate_of_hf | `dcae786cd8` | 2.13 |
| `long_finned_pilot_whale/sound/75004025.wav` | long_finned_pilot_whale | duplicate_of_hf | `6134fb8c65` | 0.74 |
| `long_finned_pilot_whale/sound/7500402E.wav` | long_finned_pilot_whale | duplicate_of_hf | `0cc4aac389` | 1.95 |
| `long_finned_pilot_whale/sound/7500402F.wav` | long_finned_pilot_whale | duplicate_of_hf | `248c97b684` | 1.95 |
| `long_finned_pilot_whale/sound/7500402I.wav` | long_finned_pilot_whale | duplicate_of_hf | `3419f7bc6f` | 1.69 |
| `long_finned_pilot_whale/sound/7500402O.wav` | long_finned_pilot_whale | duplicate_of_hf | `cdc162668a` | 1.52 |
| `long_finned_pilot_whale/sound/75004033.wav` | long_finned_pilot_whale | duplicate_of_hf | `2fbbbe84c9` | 1.39 |
| `long_finned_pilot_whale/sound/7500403A.wav` | long_finned_pilot_whale | duplicate_of_hf | `77a71d9020` | 0.89 |
| `long_finned_pilot_whale/sound/7500403J.wav` | long_finned_pilot_whale | duplicate_of_hf | `fbc07dfbdc` | 2.25 |
| `long_finned_pilot_whale/sound/7500403N.wav` | long_finned_pilot_whale | duplicate_of_hf | `4305868f0a` | 1.07 |
| `long_finned_pilot_whale/sound/7500502J.wav` | long_finned_pilot_whale | duplicate_of_hf | `c146bfd526` | 2.28 |
| `long_finned_pilot_whale/sound/7500502Q.wav` | long_finned_pilot_whale | duplicate_of_hf | `3aef79d975` | 1.48 |
| `long_finned_pilot_whale/sound/7500502R.wav` | long_finned_pilot_whale | duplicate_of_hf | `312e957de2` | 1.38 |
| `long_finned_pilot_whale/sound/7500502S.wav` | long_finned_pilot_whale | duplicate_of_hf | `727384f5ef` | 1.71 |
| `long_finned_pilot_whale/sound/7500502T.wav` | long_finned_pilot_whale | duplicate_of_hf | `2f9b5d3129` | 1.05 |
| `long_finned_pilot_whale/sound/7500502U.wav` | long_finned_pilot_whale | duplicate_of_hf | `385f57f715` | 2.11 |
| `long_finned_pilot_whale/sound/7500502V.wav` | long_finned_pilot_whale | duplicate_of_hf | `d3f59c055a` | 2.04 |
| `long_finned_pilot_whale/sound/7500502W.wav` | long_finned_pilot_whale | duplicate_of_hf | `08315f3798` | 2.05 |
| `long_finned_pilot_whale/sound/7500502X.wav` | long_finned_pilot_whale | duplicate_of_hf | `32152fb0e3` | 3.77 |
| `long_finned_pilot_whale/sound/7500502Z.wav` | long_finned_pilot_whale | duplicate_of_hf | `d020ceb3de` | 3.49 |
| `long_finned_pilot_whale/sound/75005031.wav` | long_finned_pilot_whale | duplicate_of_hf | `1c8f43a667` | 1.27 |
| `long_finned_pilot_whale/sound/75005032.wav` | long_finned_pilot_whale | duplicate_of_hf | `5e7ae0c193` | 4.75 |
| `long_finned_pilot_whale/sound/75005039.wav` | long_finned_pilot_whale | duplicate_of_hf | `66b46876ee` | 2.92 |
| `long_finned_pilot_whale/sound/7500503L.wav` | long_finned_pilot_whale | duplicate_of_hf | `96993173cf` | 1.85 |
| `long_finned_pilot_whale/sound/77028008.wav` | long_finned_pilot_whale | duplicate_of_hf | `6fc857236f` | 1.03 |
| `long_finned_pilot_whale/sound/77028009.wav` | long_finned_pilot_whale | duplicate_of_hf | `2f19f07513` | 1.11 |
| `long_finned_pilot_whale/sound/7702800U.wav` | long_finned_pilot_whale | duplicate_of_hf | `0ffe0854ad` | 0.94 |
| `long_finned_pilot_whale/sound/7702800V.wav` | long_finned_pilot_whale | duplicate_of_hf | `19b3bc1a0c` | 1.04 |
| `long_finned_pilot_whale/sound/7702800X.wav` | long_finned_pilot_whale | duplicate_of_hf | `0086a8bb6c` | 1.33 |
| `long_finned_pilot_whale/sound/77028010.wav` | long_finned_pilot_whale | duplicate_of_hf | `000a335de2` | 1.25 |
| `long_finned_pilot_whale/sound/77028015.wav` | long_finned_pilot_whale | duplicate_of_hf | `e7ce7b50e8` | 1.36 |
| `long_finned_pilot_whale/sound/77028017.wav` | long_finned_pilot_whale | duplicate_of_hf | `2de70bcffd` | 1.42 |
| `long_finned_pilot_whale/sound/77028018.wav` | long_finned_pilot_whale | duplicate_of_hf | `fb91ae95c6` | 1.20 |
| `long_finned_pilot_whale/sound/7702801D.wav` | long_finned_pilot_whale | duplicate_of_hf | `5c3d0c7463` | 1.37 |
| `long_finned_pilot_whale/sound/7702801F.wav` | long_finned_pilot_whale | duplicate_of_hf | `4845bf1461` | 1.30 |
| `long_finned_pilot_whale/sound/7702801K.wav` | long_finned_pilot_whale | duplicate_of_hf | `d99f91ccca` | 0.90 |
| `long_finned_pilot_whale/sound/7702801L.wav` | long_finned_pilot_whale | duplicate_of_hf | `110ae7a153` | 0.46 |
| _(... 150 more rows; see CSV at `outputs/metrics/data_expansion_class_counts.csv` for the summary)_ |

## Notes on the 5 missing classes

- The IA Best-Of mirror only ships per-species ZIPs for 12 species; of our 8 targets, only **long_finned_pilot_whale**, **short_finned_pilot_whale**, and **melon_headed_whale** are present.
- The remaining 5 (`spinner_dolphin`, `striped_dolphin`, `clymene_dolphin`, `white_sided_dolphin`, `common_dolphin`) are absent from IA Best-Of and the WHOI official site is still under maintenance (checked 2026-05-17 08:30).
- **Impact:** the smallest classes (`white_sided_dolphin` n=55, `common_dolphin` n=52, `clymene_dolphin` n=63) are exactly the ones that the accuracy gap analysis identified as the bottleneck for ≥0.93 — but they are *not* the classes IA Best-Of can expand. Any data-driven improvement therefore lifts the *Globicephala* pair, which was already near-saturated.
