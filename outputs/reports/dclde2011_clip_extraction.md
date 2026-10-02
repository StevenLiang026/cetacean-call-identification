# DCLDE 2011 clip extraction report (2026-05-17)

- Target sample rate: 22050 Hz
- Clip length: 4.0 s (stride 4.0 s)
- Energy keep quantile: 0.5 (drops bottom 50% by RMS)
- Per-file cap: 60 clips
- Per-class-per-split cap: 300 clips
- Dedup against HF mirror: yes (waveform hash, per class)
- Dedup within DCLDE: yes (global seen-hash set)

## Per-class-per-split clips kept

| split | class_id | clips kept |
|---|---|---:|
| development | common_dolphin | 289 |
| development | melon_headed_whale | 300 |
| development | spinner_dolphin | 300 |
| evaluation | common_dolphin | 115 |
| evaluation | melon_headed_whale | 62 |
| evaluation | spinner_dolphin | 59 |
| **total** | | **1125** |

## Audit row count (CSV)

Total inventory rows (incl. decode-fails / status reports): 1125.
Full CSV: `outputs/metrics/dclde2011_clip_inventory.csv`.