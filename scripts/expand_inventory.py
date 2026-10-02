"""Expand the local dataset using the Internet Archive Best-Of mirror.

For each of the 3 IA Best-Of species ZIPs that match a class in the locked
8-class shortlist, this script:

  1. Extracts the ZIP into an external staging dir
     (``data/raw/watkins/ia_best_of/extracted/<species>/``).
  2. Decodes each audio file to 16-bit PCM WAV at 22050 Hz mono.
  3. Computes a 64-sample-decimated waveform hash; deduplicates against
     the existing HF-mirror extraction in
     ``data/raw/watkins/extracted/<class>/``.
  4. Copies unique files to ``data/raw/watkins/extracted_v2/<class>/``
     with new recording_id ``<class>__ia_<NNN>`` so they don't collide with
     HF recording_ids.
  5. Writes a merged inventory + dedup report:
       outputs/reports/data_expansion_inventory.md
       outputs/metrics/data_expansion_class_counts.csv

NO raw audio enters the project repo; only the (new) manifest + splits.
The original HF-mirror extracted dir is read-only here.
"""
from __future__ import annotations

import csv
import hashlib
import io
import sys
import time
import zipfile
from collections import defaultdict
from pathlib import Path

import numpy as np
import soundfile as sf


PROJECT_ROOT = Path(__file__).resolve().parents[1]
WATKINS_ROOT = Path(r"data/raw/watkins")
IA_DIR = WATKINS_ROOT / "ia_best_of"
HF_EXTRACTED = WATKINS_ROOT / "extracted"
EXPANDED_EXTRACTED = WATKINS_ROOT / "extracted_v2"
PROJECT_OUTPUTS = PROJECT_ROOT / "outputs"
INVENTORY_MD = PROJECT_OUTPUTS / "reports" / "data_expansion_inventory.md"
CLASS_COUNTS_CSV = PROJECT_OUTPUTS / "metrics" / "data_expansion_class_counts.csv"

# Mapping IA zip stem -> canonical project class_id (must exist in HF extracted).
IA_TO_CLASS: dict[str, str] = {
    "long_finned_pilot_whale": "long_finned_pilot_whale",
    "short_finned_pilot_whale": "short_finned_pilot_whale",
    "melon_headed_whale":       "melon_headed_whale",
}

# All 8 canonical classes used by the project.
PROJECT_CLASSES: list[str] = [
    "spinner_dolphin",
    "striped_dolphin",
    "long_finned_pilot_whale",
    "short_finned_pilot_whale",
    "clymene_dolphin",
    "melon_headed_whale",
    "white_sided_dolphin",
    "common_dolphin",
]


def _decimated_waveform_hash(x: np.ndarray) -> str:
    """Hash for dedup: float32 waveform decimated to 64 samples and rounded.

    Two different recordings should produce different hashes; two saved
    versions of the same recording (different headers, padding, etc.)
    should collide.
    """
    if x.size == 0:
        return "EMPTY"
    if x.size >= 64:
        idx = np.linspace(0, x.size - 1, 64).astype(int)
        decim = x[idx]
    else:
        decim = np.concatenate([x, np.zeros(64 - x.size, dtype=np.float32)])
    # Quantise so tiny encoding differences hash the same.
    quant = np.round(decim * 1000).astype(np.int32)
    h = hashlib.sha1()
    h.update(quant.tobytes())
    # Include duration & energy bucket to reduce false positives further.
    duration_s = x.size  # # samples (sr factored out separately)
    energy_bucket = int(np.round(np.sum(x ** 2) * 100))
    h.update(f"{duration_s}|{energy_bucket}".encode("utf-8"))
    return h.hexdigest()


def _load_audio_to_float32_mono(data: bytes) -> tuple[np.ndarray, int]:
    bio = io.BytesIO(data)
    x, sr = sf.read(bio, dtype="float32", always_2d=False)
    if x.ndim > 1:
        x = x.mean(axis=1)
    return x.astype(np.float32, copy=False), int(sr)


def _normalize_and_decimate(x: np.ndarray, sr: int) -> np.ndarray:
    """Resample to 22050 mono for hash comparison consistency."""
    from scipy.signal import resample_poly
    from math import gcd
    target = 22050
    if sr == target:
        return x
    g = gcd(sr, target)
    return resample_poly(x, target // g, sr // g).astype(np.float32, copy=False)


def index_hf_extracted() -> dict[str, dict]:
    """Walk the HF extracted dir, build (class_id, recording_id) -> hash index."""
    out: dict[str, dict] = {c: {} for c in PROJECT_CLASSES}
    for class_dir in HF_EXTRACTED.iterdir():
        if not class_dir.is_dir():
            continue
        cls = class_dir.name
        if cls not in PROJECT_CLASSES:
            continue
        for wav_path in sorted(class_dir.glob("*.wav")):
            try:
                x, sr = sf.read(str(wav_path), dtype="float32", always_2d=False)
                if x.ndim > 1:
                    x = x.mean(axis=1)
                x = _normalize_and_decimate(x.astype(np.float32, copy=False), int(sr))
                h = _decimated_waveform_hash(x)
            except Exception as e:
                print(f"  [warn] cannot read HF {wav_path}: {e}", file=sys.stderr, flush=True)
                continue
            out[cls][wav_path.name] = {
                "hash": h,
                "duration_s": float(len(x) / 22050.0),
                "size": wav_path.stat().st_size,
            }
    return out


def extract_ia_zip(zip_path: Path, class_id: str,
                   hf_hashes: set[str],
                   out_dir: Path,
                   ) -> tuple[int, int, list[dict]]:
    """Extract a single IA Best-Of ZIP. Returns (kept, dropped, per-file records)."""
    kept = 0
    dropped = 0
    rows: list[dict] = []
    out_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path) as zf:
        # Audio members only.
        members = sorted(
            (m for m in zf.infolist()
             if not m.is_dir() and m.filename.lower().endswith((".wav", ".aif", ".aiff", ".flac"))),
            key=lambda m: m.filename,
        )
        for slot, mem in enumerate(members):
            try:
                with zf.open(mem) as f:
                    data = f.read()
                x, sr = _load_audio_to_float32_mono(data)
                x_norm = _normalize_and_decimate(x, sr)
                h = _decimated_waveform_hash(x_norm)
            except Exception as e:
                rows.append({
                    "ia_filename": mem.filename, "class_id": class_id,
                    "status": "decode_failed", "reason": str(e),
                    "hash": "", "duration_s": 0.0, "kept": 0,
                })
                continue
            if h in hf_hashes:
                rows.append({
                    "ia_filename": mem.filename, "class_id": class_id,
                    "status": "duplicate_of_hf", "reason": "waveform hash hit",
                    "hash": h, "duration_s": float(len(x_norm) / 22050.0),
                    "kept": 0,
                })
                dropped += 1
                continue
            # Unique → save as PCM_16 WAV @ 22050.
            rec_id = f"{class_id}__ia_{slot:03d}"
            wav_out = out_dir / f"{rec_id}.wav"
            sf.write(str(wav_out), x_norm, 22050, subtype="PCM_16", format="WAV")
            rows.append({
                "ia_filename": mem.filename, "class_id": class_id,
                "status": "kept_unique", "reason": "new vs HF",
                "hash": h, "duration_s": float(len(x_norm) / 22050.0),
                "kept": 1,
            })
            kept += 1
            hf_hashes.add(h)  # avoid intra-source duplicates inside the same ZIP
    return kept, dropped, rows


def main() -> int:
    print("Indexing HF extracted dir ...", flush=True)
    hf_index = index_hf_extracted()
    hf_class_counts = {c: len(v) for c, v in hf_index.items()}
    print("HF class counts:")
    for c in PROJECT_CLASSES:
        print(f"  {c}: {hf_class_counts.get(c, 0)}", flush=True)

    all_hf_hashes_by_class: dict[str, set[str]] = {
        c: {info["hash"] for info in hf_index[c].values()} for c in PROJECT_CLASSES
    }

    print("\nProcessing IA Best-Of ZIPs ...", flush=True)
    ia_kept_per_class: dict[str, int] = defaultdict(int)
    ia_dropped_per_class: dict[str, int] = defaultdict(int)
    all_rows: list[dict] = []
    for ia_stem, class_id in IA_TO_CLASS.items():
        zip_path = IA_DIR / f"{ia_stem}.zip"
        if not zip_path.exists():
            print(f"  [skip] {zip_path} not present", flush=True)
            continue
        out_dir = EXPANDED_EXTRACTED / class_id
        kept, dropped, rows = extract_ia_zip(
            zip_path, class_id, all_hf_hashes_by_class[class_id], out_dir,
        )
        ia_kept_per_class[class_id] += kept
        ia_dropped_per_class[class_id] += dropped
        all_rows.extend(rows)
        print(f"  {ia_stem}: kept={kept}, dropped_as_duplicate={dropped}", flush=True)

    # --- Write report -------------------------------------------------------
    INVENTORY_MD.parent.mkdir(parents=True, exist_ok=True)
    CLASS_COUNTS_CSV.parent.mkdir(parents=True, exist_ok=True)

    total_hf = sum(hf_class_counts.values())
    total_ia_kept = sum(ia_kept_per_class.values())
    total_ia_dropped = sum(ia_dropped_per_class.values())
    expanded_total = total_hf + total_ia_kept

    lines = ["# Data expansion inventory (2026-05-17)", ""]
    lines.append(f"- HF mirror extracted dir: `{HF_EXTRACTED}`")
    lines.append(f"- IA Best-Of staging dir: `{EXPANDED_EXTRACTED}`")
    lines.append(f"- IA source: `{IA_DIR}` (3 per-species ZIPs)")
    lines.append("")
    lines.append("## Per-class counts (HF → +IA → expanded)")
    lines.append("")
    lines.append("| class_id | HF count | IA kept | IA dropped (dup) | expanded total |")
    lines.append("|---|---:|---:|---:|---:|")
    for cls in PROJECT_CLASSES:
        hf_n = hf_class_counts.get(cls, 0)
        ia_k = ia_kept_per_class.get(cls, 0)
        ia_d = ia_dropped_per_class.get(cls, 0)
        lines.append(f"| {cls} | {hf_n} | {ia_k} | {ia_d} | {hf_n + ia_k} |")
    lines.append(f"| **total** | **{total_hf}** | **{total_ia_kept}** | **{total_ia_dropped}** | **{expanded_total}** |")
    lines.append("")
    lines.append("## Sources NOT available for the other 5 classes")
    lines.append("")
    for cls in PROJECT_CLASSES:
        if cls not in IA_TO_CLASS.values():
            lines.append(f"- `{cls}` — no IA Best-Of ZIP available; WHOI official still in maintenance.")
    lines.append("")
    lines.append("## Per-file decisions (sample)")
    lines.append("")
    lines.append("First 50 IA files and the dedup decision (`kept_unique`, `duplicate_of_hf`, `decode_failed`):")
    lines.append("")
    lines.append("| ia_filename | class_id | status | hash (prefix) | duration_s |")
    lines.append("|---|---|---|---|---:|")
    for r in all_rows[:50]:
        h = r["hash"][:10] if r["hash"] else ""
        lines.append(f"| `{r['ia_filename']}` | {r['class_id']} | {r['status']} | `{h}` | {r['duration_s']:.2f} |")
    if len(all_rows) > 50:
        lines.append(f"| _(... {len(all_rows) - 50} more rows; see CSV at "
                     f"`outputs/metrics/data_expansion_class_counts.csv` for the summary)_ |")
    lines.append("")
    lines.append("## Notes on the 5 missing classes")
    lines.append("")
    lines.append("- The IA Best-Of mirror only ships per-species ZIPs for 12 species; "
                 "of our 8 targets, only **long_finned_pilot_whale**, "
                 "**short_finned_pilot_whale**, and **melon_headed_whale** are present.")
    lines.append("- The remaining 5 (`spinner_dolphin`, `striped_dolphin`, "
                 "`clymene_dolphin`, `white_sided_dolphin`, `common_dolphin`) are absent "
                 "from IA Best-Of and the WHOI official site is still under maintenance "
                 "(checked 2026-05-17 08:30).")
    lines.append("- **Impact:** the smallest classes (`white_sided_dolphin` n=55, "
                 "`common_dolphin` n=52, `clymene_dolphin` n=63) are exactly the ones that "
                 "the accuracy gap analysis identified as the bottleneck for ≥0.93 — but "
                 "they are *not* the classes IA Best-Of can expand. Any data-driven "
                 "improvement therefore lifts the *Globicephala* pair, which was already "
                 "near-saturated.")
    lines.append("")
    INVENTORY_MD.write_text("\n".join(lines), encoding="utf-8")
    print(f"\nWrote inventory: {INVENTORY_MD}")

    with CLASS_COUNTS_CSV.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["class_id", "hf_count", "ia_kept", "ia_dropped", "expanded_total"])
        for cls in PROJECT_CLASSES:
            hf_n = hf_class_counts.get(cls, 0)
            ia_k = ia_kept_per_class.get(cls, 0)
            ia_d = ia_dropped_per_class.get(cls, 0)
            w.writerow([cls, hf_n, ia_k, ia_d, hf_n + ia_k])
    print(f"Wrote class counts: {CLASS_COUNTS_CSV}")

    if total_ia_kept == 0:
        print("\nNO unique IA files kept; the expansion is a no-op and the locked manifest is unchanged.")
        return 0

    pct_growth = total_ia_kept / max(total_hf, 1) * 100
    print(f"\nExpanded: +{total_ia_kept} unique IA files ({pct_growth:.1f}% of HF total).")
    if pct_growth < 10.0:
        print("[note] Expansion <10% — flagging as 'limited'.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
