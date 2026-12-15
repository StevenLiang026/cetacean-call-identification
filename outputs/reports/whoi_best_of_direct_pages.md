# WHOI Best-of direct-page probe (2026-05-17 09:27)

> **Correction (December 2026).** Point 1 of "What this validates" goes further than the evidence. Equal per-code
> file counts show that the mirror holds as many files per class as the Best-of pages list; they do not show
> that the contents are the same, so "a complete copy" is not established here. The content check that was made,
> on 8 sampled files, is described in the note at the top of `outputs/reports/whoi_best_of_dedup_report.md`.

## Live WHOI server status

| URL | curl response |
|---|---|
| `https://cis.whoi.edu/science/B/whalesounds/` | **302 → `https://maintenance.whoi.edu`** |
| `https://cis.whoi.edu/science/B/whalesounds/bestOf.cfm?code=BD15L` | **302 → `https://maintenance.whoi.edu?code=BD15L`** |
| `https://whoicf2.whoi.edu/science/B/whalesounds/bestOf.cfm?code=BD15L` | **302 → `https://maintenance.whoi.edu?code=BD15L`** |
| `https://cis.whoi.edu/science/B/whalesounds/WhaleSounds/7100100C.wav` | **302 → `https://maintenance.whoi.edu`** |
| `https://cis.whoi.edu/` (host root) | **302 → `https://maintenance.whoi.edu`** |
| `https://whoicf2.whoi.edu/` (host root) | **302 → `https://maintenance.whoi.edu`** |

**Every URL under both WHOI hosts** returns the same blanket 302 redirect
to `maintenance.whoi.edu` (verified 2026-05-17 13:26 UTC via `curl -sIL`).
There is no carve-out — direct Best-of pages, asset paths, host roots
all redirect. The pack's premise that direct Best-of pages bypass the
maintenance redirect did not hold at the time of this probe.

## Fallback used: Wayback Machine 2021 snapshot

The Internet Archive Wayback Machine has a 2021-03-06 snapshot of the
WHOI Best-of pages. Using
`https://web.archive.org/web/20210306081532/https://cis.whoi.edu/science/B/whalesounds/bestOf.cfm?code=<CODE>`
the page renders correctly, including the audio file table.

## Per-code Best-of probe (Wayback 2021)

| code | species (from page H3) | unique `WhaleSounds/<id>.wav` links | HF mirror count | match |
|---|---|---:|---:|:---:|
| `BD15L` | Spinner Dolphin | **114** | 114 | ✓ |
| `BD15C` | Striped Dolphin | **81** | 81 | ✓ |
| `BD15B` | Clymene Dolphin | **63** | 63 | ✓ |
| `BE3C`  | Long-Finned Pilot Whale | **70** | 70 | ✓ |
| `BE3D`  | Short-Finned (Pacific) Pilot Whale | **67** | 67 | ✓ |
| `BD10A` | Melon Headed Whale | **63** | 63 | ✓ |
| `BD6A`  | White-sided Dolphin | **55** | 55 | ✓ |
| `BD3B`  | Common Dolphin | **52** | 52 | ✓ |
| **total** |  | **565** | **565** | ✓ |

## URL pattern recovered

Best-of audio files live at:

```
https://cis.whoi.edu/science/B/whalesounds/WhaleSounds/<8-char-alphanumeric-ID>.wav
```

Examples discovered for BD15L: `7100100C.wav`, `7100100N.wav`,
`7100100X.wav`, ..., `71001014.wav`. **No species code in the filename**;
the page maps these numeric IDs to the species.

The full per-code link inventory is in
`outputs/metrics/whoi_best_of_direct_links.csv`.

## What this validates

1. **The WHOI Best-of catalogue for our 8 target classes is exhausted at
   565 cuts** — the same number we already have in the HF mirror. No
   per-class counts differ. This independently confirms the HF mirror
   is a complete copy of WHOI's Best-of subset for these species, not a
   filtered/down-sampled extract.
2. **The mirror's species name handling is correct**: HF's
   `Short-Finned_Pacific_Pilot_Whale` (which we aliased to
   `short_finned_pilot_whale`) is exactly what WHOI lists for BE3D
   ("Short-Finned (Pacific) Pilot Whale").

## Implications for the accuracy sprint

- The Best-of route adds **0 new training samples**. The locked
  565-recording dataset already covers the entire Best-of for these
  classes.
- The only true new-data route remains the **master tape collection**
  (WHOI's All-Cuts / per-tape ZIPs). See
  `outputs/reports/whoi_master_pages_probe.md`.
