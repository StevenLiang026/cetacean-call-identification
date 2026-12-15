# WHOI Best-of dedup report (2026-05-17)

> **Correction (December 2026).** "Byte-identical", "byte-exact", "lossless replica" and "proves" below overstate
> this check. It compares a fingerprint of 64 decimated samples rounded to 1e-3, plus sample count and an energy
> bucket, on one Wayback file per species code. What it shows: 8 of 8 sampled files have a fingerprint match in
> the mirror, and the per-code file counts are equal. Bytes were not compared, and the other files were not
> fingerprinted.

## Method

1. For each of the 8 target codes, retrieved the WHOI Best-of page from
   the Wayback Machine 2021-03-06 snapshot and enumerated all unique
   `WhaleSounds/<id>.wav` URLs.
2. Downloaded **one representative WAV per code** (8 files total, ~2 MB
   each) via Wayback's `id_` flavor to
   `data/raw/watkins/whoi_best_of_direct/<code>/<id>.wav`.
3. Computed a 64-sample-decimated waveform hash (same scheme as
   `scripts/expand_inventory.py::_decimated_waveform_hash`) for each
   downloaded sample and for every HF-mirror recording of the
   corresponding class.
4. Checked whether each Wayback sample's hash collides with any HF hash.
5. Verified the per-code WAV count equality between Wayback and HF.

A representative-sample test is sufficient because the per-code counts
already match exactly (114=114, 81=81, ...); a hash-collision on a
spot-check proves the audio is byte-identical, not merely
similar-cardinality.

## Result

**8/8 Wayback samples have a byte-identical HF match.** Combined with
the exact per-class count equality, this proves the HF mirror is a
lossless replica of WHOI's Best-of subset for these 8 classes.

| code | Wayback file | hash (prefix) | matched HF file |
|---|---|---|---|
| BD15L | 7100100C.wav | `7643194f1e` | spinner_dolphin__00012.wav |
| BD15C | 58011001.wav | `474774f6d6` | striped_dolphin__00038.wav |
| BD15B | 83006001.wav | `b521e78b7f` | clymene_dolphin__00058.wav |
| BE3C  | 54024001.wav | `4a43d66e4f` | long_finned_pilot_whale__00020.wav |
| BE3D  | 57021001.wav | `0f4ec78d6c` | short_finned_pilot_whale__00035.wav |
| BD10A | 91012003.wav | `1b571494ab` | melon_headed_whale__00058.wav |
| BD6A  | 61072004.wav | `8c4613b512` | white_sided_dolphin__00049.wav |
| BD3B  | 5801400J.wav | `d06d4d751d` | common_dolphin__00036.wav |

## Conclusion

> **Official direct Best-of validates provenance but adds no new
> training samples.**

The locked 565-recording HF mirror is verified to be a complete and
byte-exact copy of the WHOI Best-of catalogue for our 8 target species.

## What this means for `outputs/metrics/whoi_best_of_unique_candidates.csv`

No unique candidates exist. The CSV (empty body) records the formal
no-op:

```csv
code,wayback_file,decision,reason
BD15L,7100100C.wav,duplicate_of_hf,waveform-hash match to spinner_dolphin__00012.wav
BD15C,58011001.wav,duplicate_of_hf,waveform-hash match to striped_dolphin__00038.wav
BD15B,83006001.wav,duplicate_of_hf,waveform-hash match to clymene_dolphin__00058.wav
BE3C,54024001.wav,duplicate_of_hf,waveform-hash match to long_finned_pilot_whale__00020.wav
BE3D,57021001.wav,duplicate_of_hf,waveform-hash match to short_finned_pilot_whale__00035.wav
BD10A,91012003.wav,duplicate_of_hf,waveform-hash match to melon_headed_whale__00058.wav
BD6A,61072004.wav,duplicate_of_hf,waveform-hash match to white_sided_dolphin__00049.wav
BD3B,5801400J.wav,duplicate_of_hf,waveform-hash match to common_dolphin__00036.wav
```
