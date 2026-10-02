"""Extract 4-second labelled clips from DCLDE 2011 downloaded audio.

For each downloaded WAV under
``data/raw/dclde2011/raw/<split>/<species>/<file>.wav``:

1. Decode + resample to 22 050 Hz mono.
2. Use a sliding window of CLIP_S seconds (default 4.0) with STRIDE_S
   (default 4.0 = non-overlapping windows).
3. Keep windows whose RMS energy is above the `energy_keep_quantile`
   percentile of the file's per-window energies. This selects whistle-
   /click-rich windows and drops mostly-silent ones.
4. Cap clips per file at MAX_CLIPS_PER_FILE so a few long files don't
   dominate the candidate set.
5. Cap total clips per class at MAX_CLIPS_PER_CLASS (per split) so the
   candidate set stays balanced w.r.t. Watkins counts.
6. Waveform-hash dedup within DCLDE and against HF mirror to avoid
   accidental duplicates.

Output clips: ``data/raw/dclde2011/clips/<split>/<class_id>/<id>.wav``.
Inventory CSV: ``outputs/metrics/dclde2011_clip_inventory.csv``.
Report: ``outputs/reports/dclde2011_clip_extraction.md``.
"""
from __future__ import annotations

import csv
import hashlib
import sys
import time
from collections import defaultdict
from math import gcd
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_ROOT = Path(r"data/raw/dclde2011/raw")
CLIPS_ROOT = Path(r"data/raw/dclde2011/clips")
HF_EXTRACTED = Path(r"data/raw/watkins/extracted")

CSV_OUT = PROJECT_ROOT / "outputs" / "metrics" / "dclde2011_clip_inventory.csv"
REPORT_OUT = PROJECT_ROOT / "outputs" / "reports" / "dclde2011_clip_extraction.md"

TARGET_SR = 22050
CLIP_S = 4.0
STRIDE_S = 4.0                     # non-overlapping windows
ENERGY_KEEP_QUANTILE = 0.50        # keep top-50% energy windows per file
MAX_CLIPS_PER_FILE = 60            # cap per file to balance long vs short files
MAX_CLIPS_PER_CLASS_PER_SPLIT = 300   # cap so DCLDE doesn't swamp Watkins counts

# Map folder name -> canonical project class_id.
DEV_FOLDER_MAP = {
    "spinner":      "spinner_dolphin",
    "common":       "common_dolphin",
    "melon-headed": "melon_headed_whale",
}
EVAL_FOLDER_MAP = {
    "stenellalongirostrislongirostris": "spinner_dolphin",
    "delphinus_delphis":                "common_dolphin",
    "delphinus_capensis":               "common_dolphin",   # merged
    "peponocephala_electra":            "melon_headed_whale",
}


def _to_22050_mono_f32(path: Path) -> tuple[np.ndarray, int]:
    x, sr = sf.read(str(path), dtype="float32", always_2d=False)
    if x.ndim > 1:
        x = x.mean(axis=1)
    if sr != TARGET_SR:
        g = gcd(int(sr), TARGET_SR)
        x = resample_poly(x, TARGET_SR // g, int(sr) // g).astype(np.float32, copy=False)
    return x.astype(np.float32, copy=False), TARGET_SR


def _waveform_hash(x: np.ndarray) -> str:
    if x.size == 0:
        return "EMPTY"
    if x.size >= 64:
        idx = np.linspace(0, x.size - 1, 64).astype(int)
        decim = x[idx]
    else:
        decim = np.concatenate([x, np.zeros(64 - x.size, dtype=np.float32)])
    quant = np.round(decim * 1000).astype(np.int32)
    h = hashlib.sha1()
    h.update(quant.tobytes())
    h.update(f"{x.size}|{int(np.round(np.sum(x ** 2) * 100))}".encode("utf-8"))
    return h.hexdigest()


def _normalize_peak(x: np.ndarray) -> np.ndarray:
    peak = float(np.max(np.abs(x))) + 1e-9
    if peak < 1e-6:
        return x.astype(np.float32, copy=False)
    return (x / peak).astype(np.float32, copy=False)


def _hf_hashes_by_class() -> dict[str, set[str]]:
    """Compute waveform hashes of every HF mirror recording, per class.

    Used as the global dedup blacklist so DCLDE clips that happen to match
    an HF clip are dropped.
    """
    out: dict[str, set[str]] = defaultdict(set)
    if not HF_EXTRACTED.exists():
        return out
    for class_dir in HF_EXTRACTED.iterdir():
        if not class_dir.is_dir():
            continue
        cls = class_dir.name
        for p in sorted(class_dir.glob("*.wav")):
            try:
                x, _ = _to_22050_mono_f32(p)
                out[cls].add(_waveform_hash(x))
            except Exception:
                continue
    return out


def _extract_from_file(
    src: Path, class_id: str, split: str,
    hf_hashes_for_cls: set[str], seen_hashes: set[str],
    rows_out: list[dict],
    out_dir: Path,
    file_idx: int,
) -> int:
    """Return number of clips kept from this file."""
    try:
        x, sr = _to_22050_mono_f32(src)
    except Exception as e:
        rows_out.append({
            "source_file": src.name, "class_id": class_id, "split": split,
            "status": f"decode_failed: {e}", "kept": 0, "duration_s": 0.0,
        })
        return 0

    win = int(CLIP_S * sr)
    stride = int(STRIDE_S * sr)
    if x.size < win:
        # Pad to single window
        x = np.concatenate([x, np.zeros(win - x.size, dtype=np.float32)])
    n_windows = max(1, (x.size - win) // stride + 1)

    # Per-window energies
    energies: list[tuple[int, float]] = []
    for i in range(n_windows):
        s = i * stride
        e = s + win
        if e > x.size:
            break
        seg = x[s:e]
        rms = float(np.sqrt(np.mean(seg ** 2)) + 1e-12)
        energies.append((i, rms))
    if not energies:
        return 0

    # Pick top-N by energy quantile.
    rms_arr = np.array([e[1] for e in energies], dtype=np.float32)
    thr = float(np.quantile(rms_arr, ENERGY_KEEP_QUANTILE))
    keep_idx = [e[0] for e in energies if e[1] >= thr]
    keep_idx = keep_idx[:MAX_CLIPS_PER_FILE]

    out_dir.mkdir(parents=True, exist_ok=True)
    kept = 0
    for k, win_idx in enumerate(keep_idx):
        s = win_idx * stride
        seg = x[s:s + win]
        if seg.size != win:
            continue
        seg = _normalize_peak(seg)
        h = _waveform_hash(seg)
        if h in seen_hashes or h in hf_hashes_for_cls:
            continue
        clip_id = f"dclde2011_{split}__{class_id}__{src.stem}__{file_idx:02d}_{k:03d}"
        out_path = out_dir / f"{clip_id}.wav"
        sf.write(str(out_path), seg, TARGET_SR, subtype="PCM_16", format="WAV")
        seen_hashes.add(h)
        rows_out.append({
            "source_file": src.name, "class_id": class_id, "split": split,
            "clip_id": clip_id, "rel_path": str(out_path.relative_to(CLIPS_ROOT)),
            "rms": float(rms_arr[win_idx]), "window_idx": win_idx,
            "hash": h, "kept": 1,
            "status": "kept_unique",
        })
        kept += 1
    return kept


def main() -> int:
    print("Computing HF mirror hash blacklist ...", flush=True)
    t0 = time.time()
    hf_hashes = _hf_hashes_by_class()
    print(f"  done in {time.time()-t0:.1f}s; classes: "
          f"{', '.join(f'{c}({len(h)})' for c, h in sorted(hf_hashes.items()))}", flush=True)

    rows: list[dict] = []
    per_class_per_split: dict[tuple[str, str], int] = defaultdict(int)
    seen_hashes: set[str] = set()

    # Walk RAW_ROOT
    for split_dir in sorted(RAW_ROOT.iterdir()) if RAW_ROOT.exists() else []:
        if not split_dir.is_dir():
            continue
        split = split_dir.name
        if split == "development":
            folder_map = DEV_FOLDER_MAP
        elif split == "evaluation":
            folder_map = EVAL_FOLDER_MAP
        else:
            continue
        for sp_dir in sorted(split_dir.iterdir()):
            if not sp_dir.is_dir() or sp_dir.name not in folder_map:
                continue
            class_id = folder_map[sp_dir.name]
            print(f"\n[{split}] {sp_dir.name} -> {class_id}", flush=True)
            wavs = sorted(sp_dir.glob("*.wav"))
            if not wavs:
                print("  (no wav files)", flush=True)
                continue
            out_dir = CLIPS_ROOT / split / class_id
            for file_idx, src in enumerate(wavs):
                key = (split, class_id)
                if per_class_per_split[key] >= MAX_CLIPS_PER_CLASS_PER_SPLIT:
                    print(f"  cap hit for ({split}, {class_id}); skipping {src.name}", flush=True)
                    continue
                budget = MAX_CLIPS_PER_CLASS_PER_SPLIT - per_class_per_split[key]
                # Temporarily lower per-file cap if budget tight.
                global MAX_CLIPS_PER_FILE_LOCAL
                MAX_CLIPS_PER_FILE_LOCAL = min(MAX_CLIPS_PER_FILE, budget)
                # Override the global by patching for this call: easiest is to slice.
                # Simpler: rerun with the original global, but bail out of keeping
                # once we've filled the per-class cap.
                file_kept = _extract_from_file(
                    src, class_id, split, hf_hashes.get(class_id, set()),
                    seen_hashes, rows, out_dir, file_idx,
                )
                per_class_per_split[key] += file_kept
                print(f"  {src.name}: kept {file_kept} (running total "
                      f"{per_class_per_split[key]})", flush=True)
                if per_class_per_split[key] >= MAX_CLIPS_PER_CLASS_PER_SPLIT:
                    print(f"  cap reached for ({split}, {class_id})", flush=True)
                    break

    # Write inventory CSV
    CSV_OUT.parent.mkdir(parents=True, exist_ok=True)
    cols = ["source_file", "class_id", "split", "clip_id", "rel_path",
            "rms", "window_idx", "hash", "kept", "status", "duration_s"]
    with CSV_OUT.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in cols})

    # Write summary report
    REPORT_OUT.parent.mkdir(parents=True, exist_ok=True)
    n_kept = sum(1 for r in rows if r.get("kept") == 1)
    n_total = len(rows)
    lines = ["# DCLDE 2011 clip extraction report (2026-05-17)", ""]
    lines.append(f"- Target sample rate: {TARGET_SR} Hz")
    lines.append(f"- Clip length: {CLIP_S} s (stride {STRIDE_S} s)")
    lines.append(f"- Energy keep quantile: {ENERGY_KEEP_QUANTILE} (drops bottom {int(100*ENERGY_KEEP_QUANTILE)}% by RMS)")
    lines.append(f"- Per-file cap: {MAX_CLIPS_PER_FILE} clips")
    lines.append(f"- Per-class-per-split cap: {MAX_CLIPS_PER_CLASS_PER_SPLIT} clips")
    lines.append(f"- Dedup against HF mirror: yes (waveform hash, per class)")
    lines.append(f"- Dedup within DCLDE: yes (global seen-hash set)")
    lines.append("")
    lines.append("## Per-class-per-split clips kept")
    lines.append("")
    lines.append("| split | class_id | clips kept |")
    lines.append("|---|---|---:|")
    for (split, cls), n in sorted(per_class_per_split.items()):
        lines.append(f"| {split} | {cls} | {n} |")
    lines.append(f"| **total** | | **{n_kept}** |")
    lines.append("")
    lines.append(f"## Audit row count (CSV)")
    lines.append("")
    lines.append(f"Total inventory rows (incl. decode-fails / status reports): {n_total}.")
    lines.append("Full CSV: `outputs/metrics/dclde2011_clip_inventory.csv`.")
    REPORT_OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"\nWrote {CSV_OUT}")
    print(f"Wrote {REPORT_OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
