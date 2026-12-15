"""Tests for the productized CLI (Stage 9 of the program-productization pack).

Coverage:
- ``lock_guard.is_lock_path`` true/false on the two locked files
- ``lock_guard.forbid_writes_to_locks`` raises on a lock path,
  silent on a non-lock path
- ``lock_guard.verify_lock_unchanged`` correctly flags
  size/mtime drift
- ``cli_commands.cmd_doctor`` runs end-to-end on the real
  configs (all 15 checks pass; exit 0); no audio needed
- ``cli_commands.cmd_audit`` returns 0 for the Watkins config (skipped without
  the audio), flags the expanded config's cross-fold source recordings, and
  returns non-zero when given a tampered baseline
- ``cli_commands.cmd_report`` returns 0 and writes a non-lock report
- ``cli_commands.main`` argparse dispatch produces a usage string
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

import pytest
import yaml

from cetacean_call_id import cli_commands as C
from cetacean_call_id import lock_guard


ROOT = Path(__file__).resolve().parents[1]
WATKINS_CFG = ROOT / "configs" / "watkins_only_locked.yaml"
EXPANDED_CFG = ROOT / "configs" / "expanded_dclde_locked.yaml"


def _make_args(**kwargs) -> argparse.Namespace:
    return argparse.Namespace(**kwargs)


def _audio_available(cfg_path: Path) -> bool:
    """True when the first recording of the config's manifest exists on disk."""
    cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    manifest = yaml.safe_load((ROOT / cfg["manifest"]).read_text(encoding="utf-8"))
    local_root = Path(manifest.get("local_root", "."))
    if not local_root.is_absolute():
        local_root = ROOT / local_root
    records = next((v for v in manifest.values()
                    if isinstance(v, list) and v and isinstance(v[0], dict) and "relative_path" in v[0]), [])
    return bool(records) and (local_root / records[0]["relative_path"]).exists()


needs_audio = pytest.mark.skipif(
    not (_audio_available(WATKINS_CFG) and _audio_available(EXPANDED_CFG)),
    reason="end-to-end audit checks need the audio under data/raw (see README, section 4)",
)


# ---- lock_guard ----------------------------------------------------------

def test_is_lock_path_matches_two_files():
    for name in ("final_result_lock.md", "expanded_result_lock.md"):
        p = ROOT / "outputs" / "reports" / name
        assert lock_guard.is_lock_path(p, ROOT)


def test_is_lock_path_rejects_other_reports():
    p = ROOT / "outputs" / "reports" / "accuracy_sprint_report.md"
    assert not lock_guard.is_lock_path(p, ROOT)


def test_forbid_writes_to_locks_raises():
    p = ROOT / "outputs" / "reports" / "final_result_lock.md"
    with pytest.raises(PermissionError):
        lock_guard.forbid_writes_to_locks(p, ROOT)


def test_forbid_writes_to_locks_silent_on_other_paths():
    p = ROOT / "outputs" / "reports" / "report_watkins_only_locked.md"
    # Should not raise.
    lock_guard.forbid_writes_to_locks(p, ROOT)


def test_verify_lock_unchanged_ok():
    p = ROOT / "outputs" / "reports" / "final_result_lock.md"
    # Read the live mtime so the test is robust across machines.
    actual_mtime = time.strftime(
        "%Y-%m-%d %H:%M:%S",
        time.localtime(p.stat().st_mtime),
    )
    res = lock_guard.verify_lock_unchanged(p, p.stat().st_size, actual_mtime)
    assert res.ok, res.detail


def test_verify_lock_unchanged_flags_size_drift():
    p = ROOT / "outputs" / "reports" / "final_result_lock.md"
    actual_mtime = time.strftime(
        "%Y-%m-%d %H:%M:%S",
        time.localtime(p.stat().st_mtime),
    )
    res = lock_guard.verify_lock_unchanged(p, p.stat().st_size - 1, actual_mtime)
    assert not res.ok
    assert "size mismatch" in res.detail


def test_verify_lock_unchanged_flags_mtime_drift():
    p = ROOT / "outputs" / "reports" / "final_result_lock.md"
    res = lock_guard.verify_lock_unchanged(p, p.stat().st_size, "1970-01-01 00:00:00")
    assert not res.ok
    assert "mtime mismatch" in res.detail


# ---- cli_commands.cmd_doctor --------------------------------------------

def _pretend_virtualenv(monkeypatch) -> None:
    """Let doctor's virtual-environment check pass whatever interpreter runs the tests.

    The check compares ``sys.prefix`` with ``sys.base_prefix``. Under conda or a system Python the two
    are equal, and the two tests below would fail for a reason unrelated to the repository.
    """
    monkeypatch.setattr(sys, "base_prefix", sys.prefix + "-base", raising=False)


def test_cmd_doctor_watkins_passes(monkeypatch):
    _pretend_virtualenv(monkeypatch)
    args = _make_args(config=str(WATKINS_CFG))
    rc = C.cmd_doctor(args)
    assert rc == 0


def test_cmd_doctor_expanded_passes(monkeypatch):
    _pretend_virtualenv(monkeypatch)
    args = _make_args(config=str(EXPANDED_CFG))
    rc = C.cmd_doctor(args)
    assert rc == 0


# ---- cli_commands.cmd_audit ---------------------------------------------

@needs_audio
def test_cmd_audit_watkins_passes():
    args = _make_args(config=str(WATKINS_CFG))
    rc = C.cmd_audit(args)
    assert rc == 0


def test_cmd_audit_expanded_flags_cross_fold_source_recordings(capsys):
    # DCLDE clips are windows cut from long recordings, and the expanded fold file puts
    # windows of one recording into several folds; audit must report that.
    args = _make_args(config=str(EXPANDED_CFG))
    rc = C.cmd_audit(args)
    assert rc != 0
    assert "[FAIL] no_source_recording_spans_folds" in capsys.readouterr().out


def test_cmd_audit_watkins_has_no_source_grouping_check(capsys):
    # Watkins recording ids carry no source-recording id, so the check does not apply.
    args = _make_args(config=str(WATKINS_CFG))
    C.cmd_audit(args)
    assert "no_source_recording_spans_folds" not in capsys.readouterr().out


def test_cmd_audit_fails_on_drifted_baseline(tmp_path):
    # Make a copy of the watkins config but with a bad size, and run audit.
    bad_cfg = yaml.safe_load(WATKINS_CFG.read_text(encoding="utf-8"))
    bad_cfg["lock_file_size_bytes"] = bad_cfg["lock_file_size_bytes"] + 1
    bad_path = tmp_path / "bad_watkins.yaml"
    bad_path.write_text(yaml.safe_dump(bad_cfg), encoding="utf-8")
    args = _make_args(config=str(bad_path))
    rc = C.cmd_audit(args)
    assert rc == 1


# ---- cli_commands.cmd_report --------------------------------------------

def test_cmd_report_writes_non_lock_artifact(tmp_path, monkeypatch):
    # Redirect the project root so the test does not write into the repository.
    monkeypatch.setattr(C, "_project_root", lambda: tmp_path)
    args = _make_args(config=str(WATKINS_CFG))
    rc = C.cmd_report(args)
    assert rc == 0
    out_path = tmp_path / "outputs" / "reports" / "report_watkins_only_locked.md"
    assert out_path.exists()
    assert "0.8766" in out_path.read_text(encoding="utf-8")
    assert not lock_guard.is_lock_path(out_path, tmp_path)


# ---- cli_commands.main dispatch -----------------------------------------

def test_main_help_exits_zero(capsys):
    with pytest.raises(SystemExit) as excinfo:
        C.main(["--help"])
    assert excinfo.value.code == 0
    captured = capsys.readouterr()
    assert "doctor" in captured.out
    assert "reproduce" in captured.out
    assert "demo-predict" in captured.out


def test_main_missing_command_exits_nonzero():
    with pytest.raises(SystemExit) as excinfo:
        C.main([])
    assert excinfo.value.code != 0


# ---- list-configs --------------------------------------------------------

def test_cmd_list_configs_finds_both_configs(capsys):
    args = _make_args()
    rc = C.cmd_list_configs(args)
    assert rc == 0
    captured = capsys.readouterr()
    assert "watkins_only_locked.yaml" in captured.out
    assert "expanded_dclde_locked.yaml" in captured.out
    assert "0.8766" in captured.out
    assert "0.9574" in captured.out


# ---- demo-predict sample-from-manifest argparse plumbing -----------------

def test_demo_predict_argparse_accepts_sample_from_manifest(capsys):
    # Exercise the real parser built by main(), not a copy of it.
    with pytest.raises(SystemExit) as excinfo:
        C.main(["demo-predict", "--help"])
    assert excinfo.value.code == 0
    out = capsys.readouterr().out
    for flag in ("--config", "--audio", "--sample-from-manifest", "--sample-class",
                 "--sample-seed", "--top-k"):
        assert flag in out


def test_demo_predict_rejects_when_neither_audio_nor_sample_given(capsys):
    args = _make_args(
        config=str(WATKINS_CFG),
        audio=None,
        sample_from_manifest=False,
        sample_class=None,
        sample_seed=20260518,
        top_k=3,
    )
    rc = C.cmd_demo_predict(args)
    assert rc == 2  # explicit failure code
    captured = capsys.readouterr()
    assert "--audio" in captured.out and "--sample-from-manifest" in captured.out


# ---- enhanced audit checks -----------------------------------------------

@needs_audio
def test_cmd_audit_enhanced_watkins_full_pass():
    args = _make_args(config=str(WATKINS_CFG))
    rc = C.cmd_audit(args)
    assert rc == 0


def test_cmd_audit_flags_drifted_n_samples_expected(tmp_path):
    # Copy + tamper n_samples_expected to a wrong value.
    bad_cfg = yaml.safe_load(WATKINS_CFG.read_text(encoding="utf-8"))
    bad_cfg["n_samples_expected"] = 999999
    bad_path = tmp_path / "bad_n.yaml"
    bad_path.write_text(yaml.safe_dump(bad_cfg), encoding="utf-8")
    args = _make_args(config=str(bad_path))
    rc = C.cmd_audit(args)
    # Other checks still pass; this one fails -> overall rc != 0
    assert rc != 0


# ---- list-configs subcommand wired into main argparse --------------------

def test_main_help_lists_list_configs_subcommand(capsys):
    with pytest.raises(SystemExit):
        C.main(["--help"])
    captured = capsys.readouterr()
    assert "list-configs" in captured.out
