#!/usr/bin/env python
"""Inventory the HF parquet snapshot, extract per-class WAV files to an external dir,
   and emit:
   - manifest.yaml             (project-internal, metadata only)
   - splits/<seed>_fold_assignments.csv  (project-internal)
   - data_inventory.md         (outputs/reports/)
   - class_sample_counts.csv   (outputs/metrics/)

   The script is read-from-HF-parquet, write-to-external-extracted, write-metadata-to-project.
   Raw audio NEVER goes into the project repo.
"""
from __future__ import annotations

import argparse
import csv
import io
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
import soundfile as sf
import yaml


CREDIT_LINE = (
    "Watkins Marine Mammal Sound Database, "
    "Woods Hole Oceanographic Institution and the New Bedford Whaling Museum."
)
SOURCE = {
    "primary_url": "https://cis.whoi.edu/science/B/whalesounds/index.cfm",
    "alternate_url": "https://whoicf2.whoi.edu/science/B/whalesounds/index.cfm",
    "news_release": "https://www.whoi.edu/press-room/news-release/historic-marine-mammal-sound-archive-now-available-online/",
    "mirror_used": "https://huggingface.co/datasets/confit/wmms-parquet",
}
LICENSE = {"academic_personal": "free", "commercial": "prohibited"}

# Provisional 8-class shortlist (from docs/data.md::Candidate defense benchmark).
PROVISIONAL_PRIMARY = {
    "spinner_dolphin":         ("Spinner Dolphin",          "BD15L", "stenella"),
    "striped_dolphin":         ("Striped Dolphin",          "BD15C", "stenella"),
    "long_finned_pilot_whale": ("Long-Finned Pilot Whale",  "BE3C",  "globicephala"),
    "short_finned_pilot_whale":("Short-Finned Pilot Whale", "BE3D",  "globicephala"),
    "clymene_dolphin":         ("Clymene Dolphin",          "BD15B", "stenella"),
    "melon_headed_whale":      ("Melon Headed Whale",       "BD10A", "peponocephala"),
    "white_sided_dolphin":     ("White-sided Dolphin",      "BD6A",  "lagenorhynchus"),
    "common_dolphin":          ("Common Dolphin",           "BD3B",  "delphinus"),
}
PROVISIONAL_BACKUP = {
    "humpback_whale": ("Humpback Whale", "AC2A", "baleen"),
    "sperm_whale":    ("Sperm Whale",    "BA2A", "physeter"),
    "fin_whale":      ("Fin Whale",      "AC1F", "baleen"),
}

# Aliases for known slug mismatches between our provisional shortlist (docs/data.md)
# and the mirror's species names. Keys are mirror slugs (after slugify); values are
# the canonical project slugs.
SLUG_ALIASES: dict[str, str] = {
    # Mirror has "Short-Finned_Pacific_Pilot_Whale" (Pacific subspecies); we map it
    # to the project's generic short_finned_pilot_whale class.
    "short_finned_pacific_pilot_whale": "short_finned_pilot_whale",
    # Mirror has "Fin,_Finback_Whale" (the comma is a Watkins idiom); map to fin_whale.
    "fin_finback_whale": "fin_whale",
}


def slugify(label: str) -> str:
    """Normalize a Watkins label string to a slug like 'spinner_dolphin'."""
    s = label.strip().lower()
    s = s.replace("-", "_").replace(" ", "_").replace("/", "_")
    out = "".join(c if c.isalnum() or c == "_" else "" for c in s)
    while "__" in out:
        out = out.replace("__", "_")
    return out.strip("_")


def find_parquet_files(root: Path) -> list[Path]:
    return sorted(p for p in root.rglob("*.parquet"))


def detect_columns(schema) -> tuple[str | None, str | None]:
    """Try to detect (audio_col, label_col) given a pyarrow schema.

    Prefer string-typed `species`/`class`/`label_name` over int-encoded `label`,
    because we want the human-readable class name.
    """
    audio_col = None
    label_col = None
    fields = list(schema)
    name_to_field = {f.name: f for f in fields}
    # 1) Find audio column
    for f in fields:
        lc = f.name.lower()
        if audio_col is None and lc in {"audio", "wav", "speech", "sound"}:
            audio_col = f.name
            break
    # 2) Find label column — string preferred
    string_priority = ["species", "class_name", "label_name", "category", "common_name"]
    for cand in string_priority:
        for f in fields:
            if f.name.lower() == cand:
                label_col = f.name
                break
        if label_col is not None:
            break
    # 3) Fallback: first string-typed column other than audio
    if label_col is None:
        for f in fields:
            if f.name == audio_col:
                continue
            if "string" in str(f.type).lower():
                label_col = f.name
                break
    # 4) Last resort: any column called label / labels / class / target / y
    if label_col is None:
        for f in fields:
            lc = f.name.lower()
            if lc in {"label", "labels", "class", "category", "y", "target"}:
                label_col = f.name
                break
    return audio_col, label_col


def extract_audio_bytes(audio_cell) -> tuple[bytes | None, str | None]:
    """Handle multiple possible HF Audio storage formats."""
    if audio_cell is None:
        return None, None
    if isinstance(audio_cell, bytes):
        return audio_cell, None
    if isinstance(audio_cell, dict):
        b = audio_cell.get("bytes")
        path = audio_cell.get("path")
        if b is not None:
            return bytes(b), path
        if path is not None:
            return None, str(path)
    return None, None


def write_wav(out_path: Path, audio_bytes: bytes) -> tuple[int, float, str]:
    """Decode bytes via soundfile, write as 16-bit PCM WAV. Return (sample_rate, duration_s, src_format)."""
    bio = io.BytesIO(audio_bytes)
    data, sr = sf.read(bio, dtype="float32", always_2d=False)
    if data.ndim > 1:
        data = data.mean(axis=1)
    # Probe original format for the manifest
    bio.seek(0)
    try:
        info = sf.info(bio)
        src_fmt = info.format
    except Exception:
        src_fmt = "unknown"
    duration_s = float(len(data) / sr) if sr else 0.0
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(out_path), data, sr, subtype="PCM_16", format="WAV")
    return int(sr), duration_s, str(src_fmt)


def stratified_fold_assign(class_id: str, recording_id: str, k: int, rng: np.random.Generator) -> int:
    """Uniform random fold per recording; despite the name, not stratified by class."""
    return int(rng.integers(0, k))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--hf-root", required=True, type=Path)
    ap.add_argument("--extract-root", required=True, type=Path,
                    help="External directory where extracted .wav files will land. "
                         "Inside the repository, use only the git-ignored data/raw/.")
    ap.add_argument("--project-root", required=True, type=Path)
    ap.add_argument("--folds", type=int, default=5)
    ap.add_argument("--seed", type=int, default=20260515)
    ap.add_argument("--min-per-class", type=int, default=20)
    ap.add_argument("--target-classes", type=int, default=8,
                    help="Cap on number of selected primary classes.")
    args = ap.parse_args(argv)

    rng = np.random.default_rng(args.seed)

    parquets = find_parquet_files(args.hf_root)
    if not parquets:
        print(f"ERROR: no parquet files found under {args.hf_root}", file=sys.stderr)
        return 2

    # Sniff the schema from the first parquet.
    sample = pq.ParquetFile(str(parquets[0]))
    audio_col, label_col = detect_columns(sample.schema_arrow)
    if audio_col is None or label_col is None:
        print("ERROR: could not detect audio/label columns.", file=sys.stderr)
        print("Found columns:", [f.name for f in sample.schema_arrow], file=sys.stderr)
        return 3
    print(f"detected columns: audio={audio_col!r}  label={label_col!r}", flush=True)

    # First pass: count rows per label across all parquets, BEFORE extracting.
    counts: dict[str, int] = defaultdict(int)
    for pq_path in parquets:
        tbl = pq.read_table(str(pq_path), columns=[label_col])
        labels = tbl[label_col].to_pylist()
        for lab in labels:
            if lab is None:
                continue
            counts[str(lab)] += 1

    print(f"\ntotal labels found: {len(counts)}; rows: {sum(counts.values())}", flush=True)
    for lab in sorted(counts, key=lambda L: -counts[L]):
        print(f"  {lab:40s}  {counts[lab]:5d}", flush=True)

    # Map detected labels to canonical project slugs (after applying aliases).
    label_to_slug: dict[str, str] = {}
    slug_to_label: dict[str, str] = {}
    for lab in counts:
        raw_slug = slugify(str(lab))
        slug = SLUG_ALIASES.get(raw_slug, raw_slug)
        label_to_slug[str(lab)] = slug
        slug_to_label.setdefault(slug, str(lab))

    # Decide which provisional class slugs are present.
    primary_present = [s for s in PROVISIONAL_PRIMARY if s in slug_to_label]
    backup_present = [s for s in PROVISIONAL_BACKUP if s in slug_to_label]
    print(f"\nprovisional primary present (count >= {args.min_per_class}):", flush=True)
    primary_keep: list[str] = []
    for s in primary_present:
        actual_lab = slug_to_label[s]
        c = counts.get(actual_lab, 0)
        keep = c >= args.min_per_class
        primary_keep.append(s) if keep else None
        print(f"  {s:30s}  label={actual_lab!r}  n={c}  {'KEEP' if keep else 'BELOW_MIN'}", flush=True)

    # Trim to target_classes
    if len(primary_keep) > args.target_classes:
        # prefer higher-count classes
        primary_keep = sorted(primary_keep, key=lambda s: -counts[slug_to_label[s]])[: args.target_classes]
    primary_keep_set = set(primary_keep)

    # If fewer than 4 primaries pass min, try to backfill from backup.
    selected_slugs: list[str] = list(primary_keep)
    if len(selected_slugs) < 4:
        for s in sorted(backup_present, key=lambda s: -counts.get(slug_to_label[s], 0)):
            if len(selected_slugs) >= 4:
                break
            if counts.get(slug_to_label[s], 0) >= args.min_per_class:
                selected_slugs.append(s)
                primary_keep_set.add(s)

    print(f"\nFINAL SELECTED CLASSES ({len(selected_slugs)}):", flush=True)
    for s in selected_slugs:
        print(f"  {s} ({slug_to_label[s]}): {counts[slug_to_label[s]]}", flush=True)

    # Second pass: extract audio for selected classes only.
    args.extract_root.mkdir(parents=True, exist_ok=True)
    manifest_recordings: list[dict] = []
    sample_rates_seen: list[int] = []
    durations: list[float] = []
    formats_seen: dict[str, int] = defaultdict(int)
    per_class_kept = defaultdict(int)
    splits_rows: list[dict] = []

    for pq_path in parquets:
        tbl = pq.read_table(str(pq_path), columns=[audio_col, label_col])
        labels = tbl[label_col].to_pylist()
        audios = tbl[audio_col].to_pylist()
        for i, (lab, audio_cell) in enumerate(zip(labels, audios)):
            if lab is None:
                continue
            slug = label_to_slug[str(lab)]
            if slug not in primary_keep_set:
                continue
            ab, src_path = extract_audio_bytes(audio_cell)
            if ab is None:
                continue
            idx = per_class_kept[slug]
            per_class_kept[slug] += 1
            rec_id = f"{slug}__{idx:05d}"
            rel = f"{slug}/{rec_id}.wav"
            out_path = args.extract_root / rel
            try:
                sr, dur, src_fmt = write_wav(out_path, ab)
            except Exception as e:
                print(f"  decode failed for {rec_id}: {e}", file=sys.stderr)
                per_class_kept[slug] -= 1
                continue
            sample_rates_seen.append(sr)
            durations.append(dur)
            formats_seen[src_fmt] += 1
            fold = stratified_fold_assign(slug, rec_id, args.folds, rng)
            manifest_recordings.append({
                "recording_id": rec_id,
                "class_id": slug,
                "source_subset": "hf_parquet_mirror",
                "relative_path": rel,
                "duration_s": float(dur),
                "sample_rate_hz": int(sr),
                "format": "wav",
                "quality_flags": [] if dur > 0.25 else ["short"],
                "split": f"fold_{fold}",
            })
            splits_rows.append({
                "recording_id": rec_id,
                "class_id": slug,
                "fold": fold,
                "split": f"fold_{fold}",
                "source_subset": "hf_parquet_mirror",
            })

    # Build classes table including non-selected (for transparency).
    all_class_entries = []
    for slug, (disp, code, group) in PROVISIONAL_PRIMARY.items():
        lab = slug_to_label.get(slug)
        local_n = counts.get(lab, 0) if lab else 0
        all_class_entries.append({
            "class_id": slug,
            "display_name": disp,
            "watkins_code": code,
            "group": group,
            "planned_role": "primary",
            "indexed_best_of_count": None,
            "local_count": int(local_n),
            "selected": slug in primary_keep_set,
            "notes": "" if slug in primary_keep_set else (
                f"present locally with {local_n} samples; below min" if lab else "not present in mirror"
            ),
        })
    for slug, (disp, code, group) in PROVISIONAL_BACKUP.items():
        lab = slug_to_label.get(slug)
        local_n = counts.get(lab, 0) if lab else 0
        all_class_entries.append({
            "class_id": slug,
            "display_name": disp,
            "watkins_code": code,
            "group": group,
            "planned_role": "backup",
            "indexed_best_of_count": None,
            "local_count": int(local_n),
            "selected": slug in primary_keep_set,
            "notes": "backup",
        })

    # Write manifest.yaml in the project (metadata only).
    manifest_path = args.project_root / "data" / "manifest.yaml"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_payload = {
        "schema_version": 1,
        "dataset_name": "watkins-marine-mammal-defense-benchmark",
        "source": SOURCE,
        "license": LICENSE,
        "credit_line": CREDIT_LINE,
        "local_root": str(args.extract_root).replace("\\", "/"),
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "classes": all_class_entries,
        "recordings": manifest_recordings,
    }
    with manifest_path.open("w", encoding="utf-8") as f:
        yaml.safe_dump(manifest_payload, f, sort_keys=False, allow_unicode=True)

    # Write splits CSV
    splits_path = args.project_root / "data" / "splits" / f"seed_{args.seed}_fold_assignments.csv"
    splits_path.parent.mkdir(parents=True, exist_ok=True)
    with splits_path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["recording_id", "class_id", "fold", "split", "source_subset"])
        w.writeheader()
        for r in splits_rows:
            w.writerow(r)

    # Write inventory report
    inv_md_path = args.project_root / "outputs" / "reports" / "data_inventory.md"
    inv_md_path.parent.mkdir(parents=True, exist_ok=True)
    lines = ["# Data inventory", ""]
    lines.append(f"- Mirror source: {SOURCE['mirror_used']}")
    lines.append(f"- HF parquet root: `{args.hf_root}`")
    lines.append(f"- Local extracted root: `{args.extract_root}`")
    lines.append(f"- Parquet files: {len(parquets)}")
    lines.append(f"- Total labels in mirror: {len(counts)}")
    lines.append(f"- Total rows in mirror: {sum(counts.values())}")
    lines.append(f"- Total extracted: {len(manifest_recordings)}  (across {len(selected_slugs)} selected classes)")
    if sample_rates_seen:
        from collections import Counter
        sr_counter = Counter(sample_rates_seen)
        lines.append(f"- Sample rates seen: {dict(sr_counter)}")
        lines.append(f"- Duration min/median/max (s): {min(durations):.2f} / {float(np.median(durations)):.2f} / {max(durations):.2f}")
        lines.append(f"- Source formats: {dict(formats_seen)}")
    lines.append("")
    lines.append("## All labels in mirror (by count, desc)")
    lines.append("")
    lines.append("| label | count | mapped slug | selected |")
    lines.append("|---|---:|---|:---:|")
    for lab in sorted(counts, key=lambda L: -counts[L]):
        slug = label_to_slug[lab]
        selected = "yes" if slug in primary_keep_set else ""
        lines.append(f"| `{lab}` | {counts[lab]} | `{slug}` | {selected} |")
    lines.append("")
    lines.append("## Selected classes summary")
    lines.append("")
    lines.append("| class_id | watkins_code | mirror count | extracted | role |")
    lines.append("|---|---|---:|---:|---|")
    for entry in all_class_entries:
        if entry["selected"]:
            extracted_n = per_class_kept.get(entry["class_id"], 0)
            lines.append(f"| {entry['class_id']} | {entry['watkins_code']} | {entry['local_count']} | {extracted_n} | {entry['planned_role']} |")
    lines.append("")
    inv_md_path.write_text("\n".join(lines), encoding="utf-8")

    # Write class_sample_counts.csv
    counts_csv = args.project_root / "outputs" / "metrics" / "class_sample_counts.csv"
    counts_csv.parent.mkdir(parents=True, exist_ok=True)
    with counts_csv.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["class_id", "display_name", "watkins_code", "planned_role", "mirror_count", "extracted_count", "selected"])
        for entry in all_class_entries:
            w.writerow([
                entry["class_id"], entry["display_name"], entry["watkins_code"],
                entry["planned_role"], entry["local_count"],
                per_class_kept.get(entry["class_id"], 0),
                "yes" if entry["selected"] else "no",
            ])

    print(f"\nWrote manifest: {manifest_path}", flush=True)
    print(f"Wrote splits:   {splits_path}", flush=True)
    print(f"Wrote inventory:{inv_md_path}", flush=True)
    print(f"Wrote counts:   {counts_csv}", flush=True)
    print(f"\nselected={len(selected_slugs)} classes; total extracted recordings={len(manifest_recordings)}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
