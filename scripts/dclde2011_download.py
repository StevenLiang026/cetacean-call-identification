"""DCLDE 2011 scoped downloader (Anonymous HTTPS, no gsutil needed).

Per the T-531 pack:
  - Download all `evaluation/` files for the 4 overlap-relevant species.
  - Download the top-5 dev WAV files (by size) per overlap species + their
    matching `.ann` files where stems align.
  - Cap total download at 25 GB; abort cleanly if over.
  - Save to ``data/raw/dclde2011/raw/<split>/<species>/<filename>``
    — NEVER inside the project repo.
  - Record everything in
    ``outputs/metrics/dclde2011_remote_files.csv``.
"""
from __future__ import annotations

import csv
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

BASE = "https://storage.googleapis.com/noaa-passive-bioacoustic"
PREFIX = "dclde/2011/dclde_2011"
ROOT = Path(r"data/raw/dclde2011/raw")
CSV_OUT = Path(__file__).resolve().parents[1] / "outputs" / "metrics" / "dclde2011_remote_files.csv"

DEV_SPECIES = ["spinner", "common", "melon-headed"]
EVAL_SPECIES_MAP = {
    "stenellalongirostrislongirostris": "spinner_dolphin",
    "delphinus_delphis":                "common_dolphin",
    "delphinus_capensis":               "common_dolphin",
    "peponocephala_electra":            "melon_headed_whale",
}
DEV_SPECIES_MAP = {
    "spinner":      "spinner_dolphin",
    "common":       "common_dolphin",
    "melon-headed": "melon_headed_whale",
}
DEV_TOP_N_WAV_PER_SPECIES = 5
MAX_TOTAL_BYTES = 25 * 1024 ** 3   # 25 GB cap


def list_prefix(prefix: str) -> list[dict]:
    out: list[dict] = []
    marker = ""
    while True:
        url = f"{BASE}/?prefix={prefix}&max-keys=1000"
        if marker:
            url += f"&marker={marker}"
        req = urllib.request.Request(url)
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = resp.read()
        root = ET.fromstring(data)
        ns = {"s": "http://doc.s3.amazonaws.com/2006-03-01"}
        last_key = ""
        for c in root.findall("s:Contents", ns):
            key = c.findtext("s:Key", default="", namespaces=ns)
            size = int(c.findtext("s:Size", default="0", namespaces=ns))
            out.append({"key": key, "size": size})
            last_key = key
        truncated = root.findtext("s:IsTruncated", default="false", namespaces=ns)
        if truncated == "true" and last_key:
            marker = last_key
        else:
            break
    return out


def download(key: str, dest: Path) -> None:
    if dest.exists() and dest.stat().st_size > 0:
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    url = f"{BASE}/{key}"
    req = urllib.request.Request(url)
    with urllib.request.urlopen(req, timeout=600) as resp, dest.open("wb") as f:
        while True:
            chunk = resp.read(1024 * 1024)
            if not chunk:
                break
            f.write(chunk)


def main() -> int:
    ROOT.mkdir(parents=True, exist_ok=True)
    CSV_OUT.parent.mkdir(parents=True, exist_ok=True)

    plan: list[tuple[str, str, int, str, Path]] = []

    # Plan dev/ downloads -------------------------------------------------
    for sp in DEV_SPECIES:
        cls = DEV_SPECIES_MAP[sp]
        prefix = f"{PREFIX}/development/{sp}/"
        files = list_prefix(prefix)
        if not files:
            print(f"[warn] no files under {prefix}", flush=True)
            continue
        wavs = sorted(
            [f for f in files if f["key"].lower().endswith(".wav")],
            key=lambda f: -f["size"],
        )
        anns = [f for f in files if f["key"].lower().endswith(".ann")]
        keep_wavs = wavs[:DEV_TOP_N_WAV_PER_SPECIES]
        wav_stems = {Path(w["key"]).stem.lower() for w in keep_wavs}
        keep_anns = [a for a in anns if Path(a["key"]).stem.lower() in wav_stems]
        if not keep_anns:
            keep_anns = sorted(anns, key=lambda f: f["size"])[:DEV_TOP_N_WAV_PER_SPECIES]
        for f in keep_wavs + keep_anns:
            dest = ROOT / "development" / sp / Path(f["key"]).name
            plan.append((f["key"], cls, f["size"], "development", dest))

    # Plan eval/ downloads (all files) ------------------------------------
    for sp, cls in EVAL_SPECIES_MAP.items():
        prefix = f"{PREFIX}/evaluation/{sp}/"
        files = list_prefix(prefix)
        for f in files:
            ext = Path(f["key"]).suffix.lower()
            if ext not in {".wav", ".ann", ".xls", ".doc", ".pdf", ".txt", ".md"}:
                continue
            dest = ROOT / "evaluation" / sp / Path(f["key"]).name
            plan.append((f["key"], cls, f["size"], "evaluation", dest))

    total_bytes = sum(p[2] for p in plan)
    print(f"\nPlanned {len(plan)} files, total {total_bytes / 1e9:.2f} GB", flush=True)
    if total_bytes > MAX_TOTAL_BYTES:
        print(f"[ABORT] plan exceeds {MAX_TOTAL_BYTES / 1e9:.1f} GB cap", file=sys.stderr)
        return 2

    rows: list[dict] = []
    done_bytes = 0
    t0 = time.time()
    for i, (key, cls, size, split, dest) in enumerate(plan, 1):
        try:
            download(key, dest)
            actual = dest.stat().st_size
            status = "ok"
        except Exception as e:
            actual = 0
            status = f"error:{e}"
        done_bytes += actual
        rows.append({
            "key": key, "class_id": cls, "split": split,
            "size_expected": size, "size_actual": actual,
            "dest": str(dest), "status": status,
        })
        elapsed = time.time() - t0
        print(f"[{i:3d}/{len(plan)}] {status:8s} {size/1e6:7.1f}MB "
              f"({done_bytes/1e9:5.2f}/{total_bytes/1e9:5.2f}GB, {elapsed:5.1f}s)  {key}",
              flush=True)

    with CSV_OUT.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=[
            "key", "class_id", "split", "size_expected",
            "size_actual", "dest", "status",
        ])
        w.writeheader()
        for r in rows:
            w.writerow(r)
    print(f"\nWrote {CSV_OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
