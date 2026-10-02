"""Build candidate + eval manifests for the DCLDE 2011 T-531 pack.

Two outputs, both leaving the locked Watkins manifest unchanged:

  data/manifest_dclde2011_candidates.yaml
    Watkins 565 + DCLDE 2011 **dev** clips for the 3 overlap classes
    (`spinner_dolphin`, `common_dolphin`, `melon_headed_whale`).
    5-fold stratified CV split written to
    `data/splits/seed_20260515_dclde2011_candidates.csv`.

  data/manifest_dclde2011_eval.yaml
    DCLDE 2011 **dev + eval** clips only (3 overlap classes after
    merging *D. capensis* and *D. delphis* into `common_dolphin`).
    5-fold stratified CV split written to
    `data/splits/seed_20260515_dclde2011_eval.csv`. NOTE — this is the
    "second benchmark" manifest; cross-validation is used here for
    stability since the official dev/eval split is small. The dev/eval
    provenance is preserved in each recording's `source_subset` field.

Hash-dedup is already enforced in `dclde2011_extract_clips.py`; this
script just reads the clip inventory and assembles manifests.

The Watkins HF manifest is read-only here — we never write to
`data/manifest.yaml`.
"""
from __future__ import annotations

import csv
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np
import yaml


PROJECT_ROOT = Path(__file__).resolve().parents[1]
WATKINS_MANIFEST = PROJECT_ROOT / "data" / "manifest.yaml"
DCLDE_CLIPS_ROOT = Path(r"data/raw/dclde2011/clips")
DCLDE_CLIP_CSV = PROJECT_ROOT / "outputs" / "metrics" / "dclde2011_clip_inventory.csv"

CANDIDATES_MANIFEST = PROJECT_ROOT / "data" / "manifest_dclde2011_candidates.yaml"
EVAL_MANIFEST = PROJECT_ROOT / "data" / "manifest_dclde2011_eval.yaml"
CANDIDATES_SPLIT = PROJECT_ROOT / "data" / "splits" / "seed_20260515_dclde2011_candidates.csv"
EVAL_SPLIT = PROJECT_ROOT / "data" / "splits" / "seed_20260515_dclde2011_eval.csv"

SEED = 20260515
K_FOLDS = 5
OVERLAP_CLASSES = ["spinner_dolphin", "common_dolphin", "melon_headed_whale"]
CREDIT_DCLDE = (
    "DCLDE 2011 Conference Data (Roch, M.A., Barkley, Y., Zhang, X., "
    "Soldevilla, M.S., Baumann-Pickering, S., Hildebrand, J.A. 2025); "
    "NOAA NCEI hosted."
)


def _load_watkins_recordings(manifest_path: Path) -> dict:
    with manifest_path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def _read_dclde_clips() -> list[dict]:
    """Return list of clip records from the clip inventory CSV."""
    if not DCLDE_CLIP_CSV.exists():
        raise FileNotFoundError(f"missing clip inventory: {DCLDE_CLIP_CSV}")
    out: list[dict] = []
    with DCLDE_CLIP_CSV.open("r", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r.get("kept") != "1":
                continue
            if not r.get("clip_id"):
                continue
            out.append(r)
    return out


def _stratified_fold_assign(items: list[tuple[str, str]], k: int, seed: int) -> dict[str, int]:
    """Stratified by class_id; deterministic given (seed, item order, classes)."""
    rng = np.random.default_rng(seed)
    by_class: dict[str, list[str]] = defaultdict(list)
    for rid, cid in items:
        by_class[cid].append(rid)
    fold_for: dict[str, int] = {}
    for cid, ids in by_class.items():
        order = list(ids)
        order.sort()
        rng.shuffle(order)
        for i, rid in enumerate(order):
            fold_for[rid] = i % k
    return fold_for


def _abs_clip_path(rel: str) -> Path:
    return (DCLDE_CLIPS_ROOT / rel).resolve()


def _build_candidates_manifest(watkins_manifest: dict, dclde_clips: list[dict]) -> None:
    """Watkins 565 + DCLDE dev clips for 3 overlap classes."""
    classes = list(watkins_manifest["classes"])
    recordings: list[dict] = []

    # Watkins recordings, paths absolutised so the merged manifest can use
    # local_root="/" + per-record absolute paths.
    watkins_local_root = Path(watkins_manifest["local_root"])
    for rec in watkins_manifest["recordings"]:
        abs_path = str((watkins_local_root / rec["relative_path"]).resolve()).replace("\\", "/")
        recordings.append({
            "recording_id": rec["recording_id"],
            "class_id": rec["class_id"],
            "source_subset": rec.get("source_subset", "watkins_hf_mirror"),
            "relative_path": abs_path,
            "duration_s": rec.get("duration_s"),
            "sample_rate_hz": rec.get("sample_rate_hz"),
            "format": rec.get("format", "wav"),
            "quality_flags": rec.get("quality_flags") or [],
            "split": rec.get("split"),
        })
    watkins_rids = {r["recording_id"] for r in recordings}

    # DCLDE dev clips for overlap classes only.
    dclde_added = 0
    for r in dclde_clips:
        if r.get("split") != "development":
            continue
        cid = r["class_id"]
        if cid not in OVERLAP_CLASSES:
            continue
        rid = r["clip_id"]
        if rid in watkins_rids:
            continue
        # Convert DCLDE clip path to be relative to a dummy local_root
        # we'll set in the manifest (we use absolute paths instead).
        recordings.append({
            "recording_id": rid,
            "class_id": cid,
            "source_subset": "dclde2011_development",
            "relative_path": str(_abs_clip_path(r["rel_path"])).replace("\\", "/"),
            "duration_s": 4.0,
            "sample_rate_hz": 22050,
            "format": "wav",
            "quality_flags": [],
            "split": None,
        })
        dclde_added += 1
    print(f"[candidates] watkins={len(watkins_rids)} + dclde_dev={dclde_added}", flush=True)

    payload = {
        "schema_version": 1,
        "dataset_name": "watkins-plus-dclde2011-candidates",
        "source": {
            "primary": "Watkins HF mirror (locked)",
            "supplement": "DCLDE 2011 dev split (3 overlap classes)",
            "supplement_bucket": "gs://noaa-passive-bioacoustic/dclde/2011/dclde_2011/development/",
        },
        "license": watkins_manifest.get("license", {}),
        "credit_line": watkins_manifest.get("credit_line", ""),
        "credit_line_supplement": CREDIT_DCLDE,
        "local_root": "/",   # records use absolute paths in relative_path
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "classes": classes,
        "recordings": recordings,
    }
    CANDIDATES_MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    with CANDIDATES_MANIFEST.open("w", encoding="utf-8") as f:
        yaml.safe_dump(payload, f, sort_keys=False, allow_unicode=True)
    print(f"Wrote {CANDIDATES_MANIFEST}")

    # Build candidates split.
    items = [(r["recording_id"], r["class_id"]) for r in recordings if r["class_id"] in
             {c["class_id"] for c in classes if c.get("selected", False)}]
    fold_for = _stratified_fold_assign(items, K_FOLDS, SEED)
    CANDIDATES_SPLIT.parent.mkdir(parents=True, exist_ok=True)
    with CANDIDATES_SPLIT.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["recording_id", "class_id", "fold", "split", "source_subset"])
        w.writeheader()
        for r in recordings:
            rid = r["recording_id"]
            if rid not in fold_for:
                continue
            w.writerow({
                "recording_id": rid,
                "class_id": r["class_id"],
                "fold": fold_for[rid],
                "split": f"fold_{fold_for[rid]}",
                "source_subset": r["source_subset"],
            })
    print(f"Wrote {CANDIDATES_SPLIT}")


def _build_eval_manifest(watkins_manifest: dict, dclde_clips: list[dict]) -> None:
    """DCLDE 2011 dev + eval, 3 overlap classes; used as the second benchmark."""
    # Reuse Watkins classes table to keep code paths consistent.
    classes = []
    for c in watkins_manifest["classes"]:
        d = dict(c)
        d["selected"] = c["class_id"] in OVERLAP_CLASSES
        classes.append(d)

    recordings: list[dict] = []
    for r in dclde_clips:
        cid = r["class_id"]
        if cid not in OVERLAP_CLASSES:
            continue
        split = r.get("split", "")
        rid = r["clip_id"]
        recordings.append({
            "recording_id": rid,
            "class_id": cid,
            "source_subset": f"dclde2011_{split}",
            "relative_path": str(_abs_clip_path(r["rel_path"])).replace("\\", "/"),
            "duration_s": 4.0,
            "sample_rate_hz": 22050,
            "format": "wav",
            "quality_flags": [],
            "split": None,
        })

    print(f"[eval] dclde clips: {len(recordings)} (dev+eval combined for 5-fold CV)", flush=True)

    payload = {
        "schema_version": 1,
        "dataset_name": "dclde2011-eval-second-benchmark",
        "source": {
            "primary": "DCLDE 2011 dev + eval splits (3 overlap classes)",
            "bucket": "gs://noaa-passive-bioacoustic/dclde/2011/dclde_2011/",
        },
        "license": {"academic_use": "free"},
        "credit_line": CREDIT_DCLDE,
        "local_root": "/",
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "classes": classes,
        "recordings": recordings,
    }
    EVAL_MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    with EVAL_MANIFEST.open("w", encoding="utf-8") as f:
        yaml.safe_dump(payload, f, sort_keys=False, allow_unicode=True)
    print(f"Wrote {EVAL_MANIFEST}")

    items = [(r["recording_id"], r["class_id"]) for r in recordings]
    fold_for = _stratified_fold_assign(items, K_FOLDS, SEED)
    EVAL_SPLIT.parent.mkdir(parents=True, exist_ok=True)
    with EVAL_SPLIT.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["recording_id", "class_id", "fold", "split", "source_subset"])
        w.writeheader()
        for r in recordings:
            rid = r["recording_id"]
            if rid not in fold_for:
                continue
            w.writerow({
                "recording_id": rid,
                "class_id": r["class_id"],
                "fold": fold_for[rid],
                "split": f"fold_{fold_for[rid]}",
                "source_subset": r["source_subset"],
            })
    print(f"Wrote {EVAL_SPLIT}")


def main() -> int:
    print("Loading Watkins HF manifest (read-only) ...", flush=True)
    watkins = _load_watkins_recordings(WATKINS_MANIFEST)
    print(f"  classes: {len(watkins['classes'])}, recordings: {len(watkins['recordings'])}", flush=True)
    dclde_clips = _read_dclde_clips()
    print(f"Loaded {len(dclde_clips)} DCLDE clip rows", flush=True)
    _build_candidates_manifest(watkins, dclde_clips)
    _build_eval_manifest(watkins, dclde_clips)
    return 0


if __name__ == "__main__":
    sys.exit(main())
