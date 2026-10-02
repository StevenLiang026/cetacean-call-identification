"""Productized CLI for the cetacean call identification project.

Five subcommands:

  doctor          environment + paths + lock-file integrity sanity check
  report          print the locked metrics + caveats from a config
  audit           verify lock-file integrity (size + SHA-256) and manifest/split consistency
  reproduce       re-run the locked experiment into a scoped output sub-tree
                  and compare macro metrics to expected within tolerance
  demo-predict    classify a single WAV with the locked Watkins-only model
                  (clearly labelled as DEMO, not an evaluation result)

Every command takes ``--config <yaml>``. ``demo-predict`` also takes
``--audio <wav>`` and ``--top-k <int>``.

Result locks (``outputs/reports/final_result_lock.md`` and
``expanded_result_lock.md``) are never written by this CLI; the
``lock_guard`` module enforces this on the small set of paths the CLI
opens for writing.
"""
from __future__ import annotations

import argparse
import csv
import os
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

import yaml

from . import lock_guard

# Lazy imports for the heavyweight experiment stack are inside the
# subcommands that need them — doctor/audit/report stay fast.


def _project_root() -> Path:
    """Project root resolved relative to this file.

    src/cetacean_call_id/cli_commands.py  →  project root is parents[2].
    """
    return Path(__file__).resolve().parents[2]


def _load_config(config_path: Path) -> dict:
    with config_path.open("r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    return cfg


def _abs(project_root: Path, rel_or_abs: str) -> Path:
    p = Path(rel_or_abs)
    return p if p.is_absolute() else (project_root / p).resolve()


# ---------------------------------------------------------------------------
# list-configs
# ---------------------------------------------------------------------------

def cmd_list_configs(args: argparse.Namespace) -> int:
    """Enumerate the YAML configs under ``configs/`` with a one-line summary each."""
    root = _project_root()
    configs_dir = root / "configs"
    if not configs_dir.exists():
        print(f"[FAIL] {configs_dir} does not exist")
        return 2
    yamls = sorted(configs_dir.glob("*.yaml"))
    if not yamls:
        print(f"[FAIL] no YAML configs found in {configs_dir}")
        return 3
    print(f"=== configs ({len(yamls)} found) — {configs_dir} ===\n")
    for p in yamls:
        try:
            cfg = _load_config(p)
        except Exception as e:
            print(f"  [error] {p.name}: {type(e).__name__}: {e}")
            continue
        em = cfg.get("expected_metrics", {}) or {}
        acc = em.get("accuracy")
        f1 = em.get("f1_macro")
        acc_s = f"{acc:.4f}" if isinstance(acc, (int, float)) else "?"
        f1_s = f"{f1:.4f}" if isinstance(f1, (int, float)) else "?"
        print(f"  - {p.name}")
        print(f"      result_name    : {cfg.get('result_name', '?')}")
        print(f"      benchmark_type : {cfg.get('benchmark_type', '?')}")
        print(f"      run_id         : {cfg.get('run_id', '?')}")
        print(f"      acc / F1       : {acc_s} / {f1_s}")
        print(f"      lock_file      : {cfg.get('lock_file', '?')}")
        print(f"      manifest       : {cfg.get('manifest', '?')}")
        print()
    print("Use any of these with: python -m cetacean_call_id <command> --config configs/<name>.yaml")
    return 0


# ---------------------------------------------------------------------------
# doctor
# ---------------------------------------------------------------------------

def cmd_doctor(args: argparse.Namespace) -> int:
    root = _project_root()
    cfg = _load_config(Path(args.config).resolve())
    print(f"=== doctor: {cfg.get('result_name', '<unknown>')} ===\n")

    checks: list[tuple[str, bool, str]] = []

    # 1. Python version
    py_ok = sys.version_info >= (3, 10)
    checks.append((
        "python_version_>=_3.10",
        py_ok,
        f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
    ))

    # 2. venv path looks right
    venv_ok = sys.prefix != getattr(sys, "base_prefix", sys.prefix)
    checks.append((
        "running_under_virtualenv",
        venv_ok,
        sys.executable,
    ))

    # 3. Key scientific deps importable
    for pkg in ("numpy", "scipy", "sklearn", "soundfile", "pywt", "yaml", "matplotlib"):
        try:
            __import__(pkg)
            checks.append((f"import_{pkg}", True, "ok"))
        except Exception as e:
            checks.append((f"import_{pkg}", False, f"{type(e).__name__}: {e}"))

    # 4. Manifest + splits exist
    manifest_path = _abs(root, cfg["manifest"])
    splits_path = _abs(root, cfg["splits"])
    checks.append((
        "manifest_exists",
        manifest_path.exists(),
        str(manifest_path),
    ))
    checks.append((
        "splits_exists",
        splits_path.exists(),
        str(splits_path),
    ))

    # 5. Lock-file integrity
    lock_rel = cfg.get("lock_file", "")
    lock_path = _abs(root, lock_rel) if lock_rel else None
    expected_size = cfg.get("lock_file_size_bytes")
    expected_mtime = cfg.get("lock_file_mtime", "")
    if lock_path and expected_size and (expected_mtime or cfg.get("lock_file_sha256")):
        res = lock_guard.verify_lock_unchanged(
            lock_path, int(expected_size), str(expected_mtime), cfg.get("lock_file_sha256"))
        checks.append(("lock_file_unchanged", res.ok, res.detail))
    else:
        checks.append(("lock_file_unchanged", False, "config missing lock_file/size/mtime"))

    # 6. Other lock unchanged too (cross-config sanity)
    for other in ("final_result_lock.md", "expanded_result_lock.md"):
        op = root / "outputs" / "reports" / other
        checks.append((
            f"sibling_lock_present_{other}",
            op.exists(),
            f"size={op.stat().st_size if op.exists() else 0}",
        ))

    # 7. Output sub-tree writable
    outsub = _abs(root, cfg.get("output_subtree", f"outputs/reproduce_{cfg.get('benchmark_type', 'unknown')}/"))
    try:
        outsub.mkdir(parents=True, exist_ok=True)
        probe = outsub / ".doctor_writable_probe"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        checks.append(("output_subtree_writable", True, str(outsub)))
    except Exception as e:
        checks.append(("output_subtree_writable", False, f"{type(e).__name__}: {e}"))

    # Print + summarise
    max_name = max(len(c[0]) for c in checks)
    n_pass = 0
    for name, ok, detail in checks:
        flag = "PASS" if ok else "FAIL"
        print(f"  [{flag}] {name:<{max_name}}  {detail}")
        if ok:
            n_pass += 1
    print(f"\n{n_pass}/{len(checks)} checks passed.")
    return 0 if n_pass == len(checks) else 1


# ---------------------------------------------------------------------------
# report
# ---------------------------------------------------------------------------

def cmd_report(args: argparse.Namespace) -> int:
    cfg = _load_config(Path(args.config).resolve())
    em = cfg.get("expected_metrics", {}) or {}
    lines: list[str] = []
    lines.append(f"=== {cfg.get('result_name', '<unknown>')} ===\n")
    lines.append(f"benchmark_type : {cfg.get('benchmark_type', '?')}")
    lines.append(f"run_id         : {cfg.get('run_id', '?')}")
    lines.append(f"config_hash    : {cfg.get('config_hash_expected', '?')}")
    lines.append(f"manifest       : {cfg.get('manifest', '?')}")
    lines.append(f"splits         : {cfg.get('splits', '?')}")
    lines.append(f"seed / folds   : {cfg.get('seed', '?')} / {cfg.get('folds', '?')}")
    lines.append(f"n samples      : {cfg.get('n_samples_expected', '?')}")
    lines.append("")
    lines.append("Locked macro metrics (tolerance ±{}):".format(cfg.get("tolerance", 0.001)))
    for k in ("accuracy", "precision_macro", "recall_macro", "f1_macro"):
        if k in em:
            lines.append(f"  {k:<16} {em[k]:.4f}")
    lines.append("")
    lines.append(f"lock file      : {cfg.get('lock_file', '?')}")
    lines.append(f"audit pointer  : {cfg.get('audit_pointer', '?')}")
    lines.append("")
    lines.append("Required source summary:")
    for line in (cfg.get("required_source_summary", "") or "").strip().splitlines():
        lines.append(f"  {line}")
    lines.append("")
    lines.append("Dataset caveat:")
    for line in (cfg.get("dataset_caveat", "") or "").strip().splitlines():
        lines.append(f"  {line}")
    lines.append("")
    lines.append("Forbidden claims (do NOT say any of these about this result):")
    for c in cfg.get("forbidden_claims", []) or []:
        lines.append(f"  - {c}")
    out = "\n".join(lines)
    print(out)

    # Also save a copy alongside other reports (not a lock file).
    root = _project_root()
    cfg_name = Path(args.config).stem
    out_path = root / "outputs" / "reports" / f"report_{cfg_name}.md"
    lock_guard.forbid_writes_to_locks(out_path, root)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(out + "\n", encoding="utf-8")
    print(f"\n(wrote {out_path})")
    return 0


# ---------------------------------------------------------------------------
# audit
# ---------------------------------------------------------------------------

def cmd_audit(args: argparse.Namespace) -> int:
    """Verify lock file integrity + manifest/split consistency + source composition.

    Checks:
      1. Lock file size + SHA-256 match the config baseline (mtime if no hash is recorded).
      6b. Clips cut from one source recording do not span folds (where ids allow the check).
      2. Manifest file exists and parses.
      3. Split file exists and parses.
      4. Every split recording_id resolves to a manifest record with matching class_id.
      5. No duplicate recording_id rows in the split.
      6. n_samples_expected (if set) matches selected-class manifest count.
      7. Per-selected-class file existence on disk (samples; bounded to keep audit fast).
    """
    from . import data as D

    root = _project_root()
    cfg = _load_config(Path(args.config).resolve())
    print(f"=== audit: {cfg.get('result_name', '?')} ===")

    checks: list[tuple[str, bool, str]] = []

    # 1. Lock file size+mtime
    lock_path = _abs(root, cfg["lock_file"])
    expected_size = int(cfg["lock_file_size_bytes"])
    expected_mtime = str(cfg.get("lock_file_mtime", ""))
    res = lock_guard.verify_lock_unchanged(
        lock_path, expected_size, expected_mtime, cfg.get("lock_file_sha256"))
    checks.append(("lock_file_integrity", res.ok, res.detail))

    # 2-3. Manifest + split parse
    manifest_path = _abs(root, cfg["manifest"])
    splits_path = _abs(root, cfg["splits"])
    manifest = None
    try:
        manifest = D.load_manifest(manifest_path)
        checks.append(("manifest_parses", True, f"{len(manifest.recordings)} records"))
    except Exception as e:
        checks.append(("manifest_parses", False, f"{type(e).__name__}: {e}"))
    split_rows: list[dict] = []
    try:
        if splits_path.exists():
            split_rows = D.load_split_csv(splits_path)
            checks.append(("splits_parses", True, f"{len(split_rows)} rows"))
        else:
            checks.append(("splits_parses", False, f"missing: {splits_path}"))
    except Exception as e:
        checks.append(("splits_parses", False, f"{type(e).__name__}: {e}"))

    # 4-5. Cross-checks: every split rid in manifest, no dup rids, class_id matches
    if manifest and split_rows:
        manifest_by_rid: dict[str, dict] = {}
        for rec in manifest.recordings:
            manifest_by_rid[rec.recording_id] = {"class_id": rec.class_id}

        # Duplicate rids in split?
        from collections import Counter
        rid_counts = Counter(r["recording_id"] for r in split_rows)
        dups = [rid for rid, n in rid_counts.items() if n > 1]
        checks.append((
            "no_duplicate_recording_id_in_split",
            len(dups) == 0,
            "ok" if not dups else f"duplicates: {len(dups)} (e.g. {dups[:3]})",
        ))

        # Every split rid in manifest?
        orphans = [r["recording_id"] for r in split_rows if r["recording_id"] not in manifest_by_rid]
        checks.append((
            "every_split_rid_in_manifest",
            len(orphans) == 0,
            "ok" if not orphans else f"{len(orphans)} orphan rids (e.g. {orphans[:3]})",
        ))

        # class_id consistency between split and manifest
        cls_mismatches = [
            r["recording_id"] for r in split_rows
            if r["recording_id"] in manifest_by_rid
            and r.get("class_id") and r["class_id"] != manifest_by_rid[r["recording_id"]]["class_id"]
        ]
        checks.append((
            "split_class_id_matches_manifest",
            len(cls_mismatches) == 0,
            "ok" if not cls_mismatches else f"{len(cls_mismatches)} mismatches (e.g. {cls_mismatches[:3]})",
        ))

    # 6. n_samples_expected vs selected-class manifest count
    if manifest:
        selected = {c.class_id for c in manifest.classes if c.selected}
        selected_recs = [rec for rec in manifest.recordings if rec.class_id in selected]
        n_expected = cfg.get("n_samples_expected")
        if n_expected is not None:
            ok = len(selected_recs) == int(n_expected)
            checks.append((
                "n_samples_expected_matches_manifest_selected_count",
                ok,
                f"expected {n_expected}, got {len(selected_recs)}",
            ))

    # 6b. Clips cut from one source recording must not span folds. Only manifests whose
    # recording ids name the source recording (DCLDE 2011 windows) can be checked.
    if split_rows:
        import re as _re
        src_folds: dict[str, set] = {}
        for r in split_rows:
            m_src = _re.match(r"dclde2011_[a-z]+__[a-z_]+__(.+)__\d+_\d+$", r["recording_id"])
            if m_src:
                src_folds.setdefault(m_src.group(1), set()).add(r.get("fold"))
        if src_folds:
            spanning = sorted(s for s, f in src_folds.items() if len(f) > 1)
            checks.append((
                "no_source_recording_spans_folds",
                not spanning,
                "ok" if not spanning else
                f"{len(spanning)} of {len(src_folds)} source recordings have clips in several folds "
                f"(recording-level leakage; e.g. {spanning[:2]})",
            ))

    # 7. Per-class file existence (sample up to 5 per class to keep audit fast)
    if manifest:
        local_root = Path(manifest.local_root)
        selected = {c.class_id for c in manifest.classes if c.selected}
        from collections import defaultdict
        miss_by_class: dict[str, int] = defaultdict(int)
        total_checked = 0
        per_class_seen: dict[str, int] = defaultdict(int)
        for rec in manifest.recordings:
            if rec.class_id not in selected:
                continue
            if per_class_seen[rec.class_id] >= 5:
                continue
            per_class_seen[rec.class_id] += 1
            ap = (local_root / rec.relative_path).resolve()
            if not ap.exists():
                miss_by_class[rec.class_id] += 1
            total_checked += 1
        miss_total = sum(miss_by_class.values())
        checks.append((
            "sampled_audio_files_exist",
            miss_total == 0,
            f"{total_checked - miss_total}/{total_checked} present" +
            ("" if miss_total == 0
             else f"  (missing per class: {dict(miss_by_class)})"),
        ))

    # Print
    max_name = max(len(c[0]) for c in checks)
    n_pass = 0
    for name, ok, detail in checks:
        flag = "PASS" if ok else "FAIL"
        print(f"  [{flag}] {name:<{max_name}}  {detail}")
        if ok:
            n_pass += 1
    print(f"\n{n_pass}/{len(checks)} audit checks passed.")
    print(f"\nOriginal bit-exact audit: {cfg.get('audit_pointer', '?')}")
    return 0 if n_pass == len(checks) else 1


# ---------------------------------------------------------------------------
# reproduce
# ---------------------------------------------------------------------------

def cmd_reproduce(args: argparse.Namespace) -> int:
    import subprocess

    root = _project_root()
    cfg = _load_config(Path(args.config).resolve())
    venv_py = sys.executable
    script = root / "scripts" / "run_experiment.py"
    manifest = _abs(root, cfg["manifest"])
    splits = _abs(root, cfg["splits"])
    outsub = _abs(root, cfg["output_subtree"])
    outsub.mkdir(parents=True, exist_ok=True)
    summary_name = f"reproduce_{Path(args.config).stem}_summary.csv"
    per_class_name = f"reproduce_{Path(args.config).stem}_per_class.csv"
    cmd = [
        venv_py, str(script),
        "--manifest", str(manifest),
        "--splits", str(splits),
        "--runs", cfg["run_id"],
        "--folds", str(cfg["folds"]),
        "--max-per-class", str(cfg["max_per_class"]),
        "--summary-csv-name", summary_name,
        "--per-class-csv-name", per_class_name,
        "--outputs-root", str(outsub),
        "--no-template-figs",
    ]
    print(f"=== reproduce: {cfg.get('result_name', '?')} ===")
    print("  command: " + " ".join(cmd))
    print(f"  outputs : {outsub}")
    print(f"  NOTE: this is a full re-run; expect several minutes to ~1 hour.")
    sys.stdout.flush()

    started = time.strftime("%Y-%m-%dT%H:%M:%S")
    proc = subprocess.run(cmd, cwd=str(root))
    if proc.returncode != 0:
        print(f"\n[FAIL] subprocess exit={proc.returncode}")
        return proc.returncode

    # Compare macros
    summary_csv = outsub / "metrics" / summary_name
    if not summary_csv.exists():
        print(f"[FAIL] expected summary CSV not found: {summary_csv}")
        return 2
    # run_experiment appends to an existing summary CSV, so compare the macro row
    # written by this run: the last one, stamped after the run started.
    macros: dict[str, float] = {}
    with summary_csv.open("r", encoding="utf-8", newline="") as f:
        rows = [r for r in csv.DictReader(f)
                if r.get("fold") == "macro" and r.get("run_id") == cfg["run_id"]
                and r.get("created_at", "") >= started]
    if rows:
        for k in ("accuracy", "precision_macro", "recall_macro", "f1_macro"):
            macros[k] = float(rows[-1][k])
    if not macros:
        print(f"[FAIL] no macro row found in {summary_csv}")
        return 3

    expected = cfg.get("expected_metrics_full_precision") or cfg.get("expected_metrics") or {}
    tol = float(cfg.get("tolerance", 0.001))
    ok_all = True
    print("\nMacro comparison (tolerance ±{}):".format(tol))
    for k in ("accuracy", "precision_macro", "recall_macro", "f1_macro"):
        if k not in expected:
            continue
        actual = macros.get(k)
        expect = float(expected[k])
        delta = actual - expect if actual is not None else float("nan")
        ok = actual is not None and abs(delta) <= tol
        ok_all = ok_all and ok
        flag = "PASS" if ok else "FAIL"
        print(f"  [{flag}] {k:<16} expected {expect:.6f}  actual {actual:.6f}  delta {delta:+.6f}")

    # Write reproduce report
    cfg_name = Path(args.config).stem
    report_path = root / "outputs" / "reports" / f"reproduce_{cfg_name}.md"
    lock_guard.forbid_writes_to_locks(report_path, root)
    lines = [
        f"# Reproduce report — {cfg.get('result_name', '?')} ({time.strftime('%Y-%m-%d %H:%M:%S')})",
        "",
        f"- Config: `{args.config}`",
        f"- Re-run output: `{summary_csv}`",
        f"- Verdict: **{'PASS' if ok_all else 'FAIL'}** (tolerance ±{tol})",
        "",
        "| metric | expected | actual | delta | within tolerance |",
        "|---|---:|---:|---:|:---:|",
    ]
    for k in ("accuracy", "precision_macro", "recall_macro", "f1_macro"):
        if k not in expected:
            continue
        actual = macros.get(k)
        expect = float(expected[k])
        delta = actual - expect if actual is not None else 0.0
        flag = "✅" if (actual is not None and abs(delta) <= tol) else "❌"
        lines.append(f"| {k} | {expect:.6f} | {actual:.6f} | {delta:+.6f} | {flag} |")
    lines.append("")
    lines.append(f"Lock pointer (not modified by this run): `{cfg.get('lock_file')}`")
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nWrote {report_path}")
    return 0 if ok_all else 1


# ---------------------------------------------------------------------------
# demo-predict
# ---------------------------------------------------------------------------

def _build_features_for_demo(x, sr, cfg_obj, templates_map):
    """Per-clip featurization mirroring experiments._build_features_for_split for ONE sample."""
    from . import features as F
    from . import templates as T
    parts = []
    if cfg_obj.use_strong_features:
        parts.append(F.stronger_acoustic_features(x, sr))
    elif cfg_obj.use_fused:
        parts.append(F.fused_acoustic_features(x, sr))
    else:
        mfcc = F.mfcc_features(x, sr)
        import numpy as np
        out = np.concatenate([F.spectral_summary(x, sr), mfcc.mean(axis=1), mfcc.std(axis=1)])
        parts.append(out.astype("float32"))
    if cfg_obj.use_template and templates_map:
        stft = F.stft_spectrogram(x, sr)
        parts.append(T.template_match_features_batch([stft], templates_map, aligned=cfg_obj.use_aligned)[0])
        if cfg_obj.use_cwt:
            cwt = F.cwt_spectrogram(x, sr)
            parts.append(T.template_match_features_batch([cwt], templates_map, aligned=cfg_obj.use_aligned)[0])
    import numpy as np
    out = np.concatenate(parts).astype(np.float32)
    return np.where(np.isfinite(out), out, 0.0)


def cmd_demo_predict(args: argparse.Namespace) -> int:
    import numpy as np
    from sklearn.preprocessing import LabelEncoder, StandardScaler
    from . import audio as A
    from . import data as D
    from . import experiments as E
    from . import features as F
    from . import templates as T

    root = _project_root()
    cfg = _load_config(Path(args.config).resolve())
    top_k = int(args.top_k)
    run_id = cfg["run_id"]

    # Resolve audio_path: either explicit --audio, or random pick via --sample-from-manifest.
    audio_path: Path | None = None
    sample_meta: dict[str, str] = {}
    if args.audio:
        audio_path = Path(args.audio).resolve()
        if not audio_path.exists():
            print(f"[FAIL] audio not found: {audio_path}")
            return 2
    elif args.sample_from_manifest:
        # Pre-load manifest to draw a random clip; deterministic via --sample-seed.
        from . import data as D
        manifest_tmp = D.load_manifest(_abs(root, cfg["manifest"]))
        local_root_tmp = Path(manifest_tmp.local_root)
        selected_classes_tmp = {c.class_id for c in manifest_tmp.classes if c.selected}
        pool: list[tuple[str, str, Path]] = []
        for rec in manifest_tmp.recordings:
            if rec.class_id not in selected_classes_tmp:
                continue
            if args.sample_class and rec.class_id != args.sample_class:
                continue
            ap = (local_root_tmp / rec.relative_path).resolve()
            if ap.exists():
                pool.append((rec.class_id, rec.recording_id, ap))
        if not pool:
            print(f"[FAIL] no candidate recordings in manifest "
                  f"(class filter: {args.sample_class or '<any>'})")
            return 2
        import random
        rng = random.Random(int(args.sample_seed))
        picked = rng.choice(pool)
        audio_path = picked[2]
        sample_meta = {
            "expected_class_id": picked[0],
            "recording_id": picked[1],
            "sample_seed": str(args.sample_seed),
            "sample_class_filter": args.sample_class or "<any>",
        }
    else:
        print("[FAIL] either --audio <wav> or --sample-from-manifest must be given")
        return 2

    print(f"=== demo-predict (DEMO ONLY — not an evaluation result) ===")
    print(f"  audio  : {audio_path}")
    print(f"  run_id : {run_id}")
    print(f"  config : {args.config}")
    if sample_meta:
        print(f"  source : manifest random pick (seed={sample_meta['sample_seed']}, "
              f"class filter={sample_meta['sample_class_filter']})")
        print(f"           expected_class_id={sample_meta['expected_class_id']}  "
              f"recording_id={sample_meta['recording_id']}")

    # Load the locked manifest + splits to train the model once (no held-out).
    manifest = D.load_manifest(_abs(root, cfg["manifest"]))
    selected_class_ids = sorted({c.class_id for c in manifest.classes if c.selected})
    le = LabelEncoder().fit(selected_class_ids)
    local_root = Path(manifest.local_root)

    train_items: list[tuple[str, str, str]] = []
    for rec in manifest.recordings:
        if rec.class_id not in selected_class_ids:
            continue
        abs_path = (local_root / rec.relative_path).resolve()
        if not abs_path.exists():
            continue
        train_items.append((rec.class_id, rec.recording_id, str(abs_path)))
    if not train_items:
        print("[FAIL] no training recordings found from manifest")
        return 3
    print(f"  training set: {len(train_items)} recordings across {len(selected_class_ids)} classes")

    run_cfg = E.PRESETS[run_id]
    cache = E.RunCache()

    # Build templates from the FULL labelled set (demo, no held-out).
    templates_map = None
    if run_cfg.use_template:
        spec_by_label: dict[str, list] = {c: [] for c in selected_class_ids}
        for cid, _rid, p in train_items:
            spec_by_label[cid].append(cache.get_stft(p, run_cfg.use_denoise))
        templates_map = T.build_class_templates(
            spec_by_label,
            k_per_class=run_cfg.k_per_class,
            strategy=run_cfg.template_strategy,
        )

    # Featurize training set and fit scaler + classifier (or ensemble).
    X_train, train_xs, sr = E._build_features_for_split(train_items, run_cfg, cache, templates_map)
    y_train_i = le.transform(np.array([cid for cid, _r, _p in train_items]))

    if run_cfg.ensemble_components:
        # Build component views.
        X_mfcc_train = np.stack([E._classical_block(x, sr) for x in train_xs], axis=0)
        X_fused_train = np.stack([F.stronger_acoustic_features(x, sr) for x in train_xs], axis=0)
        weights = {cid: 1.0 / len(run_cfg.ensemble_components) for cid in run_cfg.ensemble_components}
        components = E._train_base_components(
            run_cfg, run_cfg.ensemble_components,
            X_train, X_fused_train, X_mfcc_train, y_train_i, run_cfg.k_per_class * 0 + 20260515,
        )
    else:
        scaler = StandardScaler().fit(X_train)
        X_train_s = scaler.transform(X_train)
        clf = E._make_classifier(run_cfg, seed=20260515)
        clf.fit(X_train_s, y_train_i)

    # Decode + prep the user's audio.
    x, _sr = A.load_audio_mono(audio_path)
    x, sr = A.prep(x, _sr, target_sr=22050, clip_seconds=4.0, denoise=run_cfg.use_denoise)
    # Featurize the single clip in batch-of-1.
    x_feat = _build_features_for_demo(x, sr, run_cfg, templates_map).reshape(1, -1)
    if x_feat.shape[1] != X_train.shape[1]:
        print(f"[FAIL] feature shape mismatch: train {X_train.shape[1]} vs demo {x_feat.shape[1]}")
        return 4

    if run_cfg.ensemble_components:
        # Build the user-audio views the same way:
        X_mfcc_one = E._classical_block(x, sr).reshape(1, -1)
        X_fused_one = F.stronger_acoustic_features(x, sr).reshape(1, -1)
        probs = E._predict_proba_components(
            components, x_feat, X_fused_one, X_mfcc_one, n_classes=len(selected_class_ids),
        )
        agg = np.zeros((1, len(selected_class_ids)), dtype=np.float32)
        for cid in run_cfg.ensemble_components:
            agg += weights[cid] * probs[cid]
        probs_vec = agg[0]
    else:
        x_feat_s = scaler.transform(x_feat)
        if hasattr(clf, "predict_proba"):
            probs_vec = clf.predict_proba(x_feat_s)[0]
        else:
            preds_only = clf.predict(x_feat_s)
            probs_vec = np.zeros(len(selected_class_ids), dtype=np.float32)
            probs_vec[preds_only[0]] = 1.0

    # Top-k
    idx_sorted = np.argsort(-probs_vec)
    print("\nTop predictions:")
    for rank, idx in enumerate(idx_sorted[:top_k]):
        cls = le.inverse_transform([int(idx)])[0]
        prob = float(probs_vec[int(idx)])
        print(f"  #{rank+1}  {cls:<28}  p={prob:.4f}")

    # Save a report to outputs/demo/
    out_dir = root / "outputs" / "demo"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"demo_predict_{Path(args.config).stem}_{audio_path.stem}.md"
    lock_guard.forbid_writes_to_locks(out_path, root)
    lines = [
        f"# DEMO prediction — {cfg.get('result_name', '?')} ({time.strftime('%Y-%m-%d %H:%M:%S')})",
        "",
        f"- audio  : `{audio_path}`",
        f"- config : `{args.config}`",
        f"- run_id : `{run_id}`",
    ]
    if sample_meta:
        lines.append(f"- sampled-from-manifest : seed={sample_meta['sample_seed']}, "
                     f"class filter={sample_meta['sample_class_filter']}")
        lines.append(f"- expected_class_id (ground truth) : `{sample_meta['expected_class_id']}`")
        lines.append(f"- recording_id : `{sample_meta['recording_id']}`")
    lines += [
        "",
        "**This is a DEMO inference on a single clip, NOT a benchmark "
        "evaluation result.** Do not cite this number as a metric.",
        "",
        "| rank | class_id | probability |",
        "|---:|---|---:|",
    ]
    for rank, idx in enumerate(idx_sorted[:top_k]):
        cls = le.inverse_transform([int(idx)])[0]
        prob = float(probs_vec[int(idx)])
        lines.append(f"| {rank+1} | {cls} | {prob:.4f} |")
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nWrote {out_path}")
    return 0


# ---------------------------------------------------------------------------
# argparse glue
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="cetacean_call_id",
        description="Productized CLI for the cetacean call ID project. "
                    "Each subcommand reads a config from configs/ and respects "
                    "the locked result files in outputs/reports/.",
    )
    sp = p.add_subparsers(dest="command", required=True)

    sub_list = sp.add_parser("list-configs", help="enumerate YAML configs under configs/ with a one-line summary")
    sub_list.set_defaults(func=cmd_list_configs)

    sub_doctor = sp.add_parser("doctor", help="environment + manifest + lock-file sanity check")
    sub_doctor.add_argument("--config", required=True)
    sub_doctor.set_defaults(func=cmd_doctor)

    sub_report = sp.add_parser("report", help="print the locked metrics + caveats from a config")
    sub_report.add_argument("--config", required=True)
    sub_report.set_defaults(func=cmd_report)

    sub_audit = sp.add_parser("audit", help="verify lock-file integrity (size + SHA-256) and manifest/split consistency")
    sub_audit.add_argument("--config", required=True)
    sub_audit.set_defaults(func=cmd_audit)

    sub_repro = sp.add_parser("reproduce", help="re-run the locked experiment and compare metrics")
    sub_repro.add_argument("--config", required=True)
    sub_repro.set_defaults(func=cmd_reproduce)

    sub_demo = sp.add_parser("demo-predict",
                             help="single-clip species prediction with the locked model "
                                  "(DEMO ONLY — not a benchmark result)")
    sub_demo.add_argument("--config", required=True)
    sub_demo.add_argument("--audio", default=None,
                          help="path to a WAV file (mutually exclusive with --sample-from-manifest)")
    sub_demo.add_argument("--sample-from-manifest", action="store_true",
                          help="pick a random clip from the locked manifest instead of --audio")
    sub_demo.add_argument("--sample-class", default=None,
                          help="restrict the random pick to this class_id "
                               "(only with --sample-from-manifest)")
    sub_demo.add_argument("--sample-seed", default=20260518, type=int,
                          help="deterministic seed for --sample-from-manifest (default 20260518)")
    sub_demo.add_argument("--top-k", default=3, type=int)
    sub_demo.set_defaults(func=cmd_demo_predict)

    args = p.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
