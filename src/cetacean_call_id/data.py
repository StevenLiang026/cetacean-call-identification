"""Manifest and split loading helpers."""
from __future__ import annotations

import csv
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


@dataclass
class ManifestClass:
    class_id: str
    display_name: str
    watkins_code: str | None
    group: str
    planned_role: str
    indexed_best_of_count: int | None
    local_count: int | None
    selected: bool
    notes: str = ""


@dataclass
class ManifestRecording:
    recording_id: str
    class_id: str
    source_subset: str
    relative_path: str
    duration_s: float | None
    sample_rate_hz: int | None
    format: str
    quality_flags: list[str] = field(default_factory=list)
    split: str | None = None


@dataclass
class Manifest:
    schema_version: int
    dataset_name: str
    source: dict[str, Any]
    license: dict[str, Any]
    credit_line: str
    local_root: str
    created_at: str
    classes: list[ManifestClass]
    recordings: list[ManifestRecording]

    @property
    def selected_classes(self) -> list[ManifestClass]:
        return [c for c in self.classes if c.selected]

    @property
    def class_id_set(self) -> set[str]:
        return {c.class_id for c in self.classes}


def _coerce_class(d: dict) -> ManifestClass:
    return ManifestClass(
        class_id=str(d["class_id"]),
        display_name=str(d.get("display_name", d["class_id"])),
        watkins_code=d.get("watkins_code"),
        group=str(d.get("group", "")),
        planned_role=str(d.get("planned_role", "primary")),
        indexed_best_of_count=d.get("indexed_best_of_count"),
        local_count=d.get("local_count"),
        selected=bool(d.get("selected", False)),
        notes=str(d.get("notes", "")),
    )


def _coerce_recording(d: dict) -> ManifestRecording:
    return ManifestRecording(
        recording_id=str(d["recording_id"]),
        class_id=str(d["class_id"]),
        source_subset=str(d.get("source_subset", "")),
        relative_path=str(d["relative_path"]),
        duration_s=d.get("duration_s"),
        sample_rate_hz=d.get("sample_rate_hz"),
        format=str(d.get("format", "wav")),
        quality_flags=list(d.get("quality_flags") or []),
        split=d.get("split"),
    )


def load_manifest(path: str | Path) -> Manifest:
    p = Path(path)
    with p.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    classes = [_coerce_class(c) for c in (data.get("classes") or [])]
    recordings = [_coerce_recording(r) for r in (data.get("recordings") or [])]
    return Manifest(
        schema_version=int(data["schema_version"]),
        dataset_name=str(data["dataset_name"]),
        source=dict(data.get("source") or {}),
        license=dict(data.get("license") or {}),
        credit_line=str(data["credit_line"]),
        local_root=str(data["local_root"]),
        created_at=str(data.get("created_at", "")),
        classes=classes,
        recordings=recordings,
    )


def load_split_csv(path: str | Path) -> list[dict]:
    p = Path(path)
    with p.open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))
