"""Minimal manifest schema tests."""
from __future__ import annotations

import textwrap
from pathlib import Path

from cetacean_call_id import data as D


def _write(p: Path, body: str) -> Path:
    p.write_text(textwrap.dedent(body).strip() + "\n", encoding="utf-8")
    return p


def test_load_minimal_manifest(tmp_path: Path):
    p = _write(tmp_path / "m.yaml", """
        schema_version: 1
        dataset_name: test
        source: {primary_url: u}
        license: {academic_personal: free}
        credit_line: x
        local_root: /tmp/x
        created_at: '2026-01-01'
        classes:
          - class_id: a
            display_name: A
            watkins_code: BD1A
            group: g
            planned_role: primary
            indexed_best_of_count: 10
            local_count: null
            selected: true
            notes: ''
        recordings:
          - recording_id: a_1
            class_id: a
            source_subset: best_of
            relative_path: a/1.wav
            duration_s: 1.0
            sample_rate_hz: 22050
            format: wav
            quality_flags: []
            split: fold_0
        """)
    m = D.load_manifest(p)
    assert m.schema_version == 1
    assert m.credit_line == "x"
    assert len(m.classes) == 1
    assert m.classes[0].class_id == "a"
    assert len(m.recordings) == 1
    assert m.recordings[0].split == "fold_0"
    assert m.selected_classes[0].class_id == "a"
