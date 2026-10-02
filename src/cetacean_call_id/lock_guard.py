"""Guardrails for the locked result files.

Two locks are sacred:

  - ``outputs/reports/final_result_lock.md`` — Watkins-only canonical
    result, locked 2026-05-17 06:13.
  - ``outputs/reports/expanded_result_lock.md`` — Expanded Watkins +
    DCLDE 2011 candidate champion, locked 2026-05-17 19:12.

Any CLI command that might write to ``outputs/`` calls
``forbid_writes_to_locks()`` before doing so, and any command that
just reads the lock files calls ``verify_lock_unchanged()`` to confirm
the file hasn't drifted from its recorded size and SHA-256 (mtime when
no hash is recorded).

This module has no third-party deps — only stdlib — so it imports
cleanly inside the venv even before scientific deps are exercised.
"""
from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass
from pathlib import Path


# Absolute paths of the two protected lock files relative to the
# project root. The CLI passes ``project_root`` so this works whether
# the user runs ``python -m cetacean_call_id ...`` from inside or
# outside the project.
LOCK_FILE_NAMES = (
    "final_result_lock.md",
    "expanded_result_lock.md",
)


@dataclass(frozen=True)
class LockCheck:
    path: Path
    ok: bool
    detail: str


def _lock_paths(project_root: Path) -> list[Path]:
    return [project_root / "outputs" / "reports" / name for name in LOCK_FILE_NAMES]


def is_lock_path(path: Path | str, project_root: Path) -> bool:
    """Return True if ``path`` is one of the two protected lock files."""
    p = Path(path).resolve()
    return any(p == lp.resolve() for lp in _lock_paths(project_root))


def forbid_writes_to_locks(target_path: Path | str, project_root: Path) -> None:
    """Raise PermissionError if ``target_path`` would overwrite a lock.

    Use this immediately before any open(..., "w") / Path.write_text
    that originates from a CLI subcommand.
    """
    if is_lock_path(target_path, project_root):
        raise PermissionError(
            f"refusing to write to locked result file: {target_path}. "
            f"Locked artefacts are read-only; create a parallel file "
            f"under outputs/reports/ with a new name instead."
        )


def sha256_of(path: Path) -> str:
    """Hex SHA-256 of a file's bytes (the portable identity of a lock file)."""
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_lock_unchanged(
    lock_path: Path,
    expected_size_bytes: int,
    expected_mtime_str: str,
    expected_sha256: str | None = None,
) -> LockCheck:
    """Verify the lock file matches the recorded baseline.

    When ``expected_sha256`` is given the check is size + content hash,
    which holds on any clone of the repository. Without a hash the
    original size + mtime check is used; ``expected_mtime_str`` is the
    human-readable "YYYY-MM-DD HH:MM:SS" string recorded in the config
    and only matches on the machine that produced the lock.
    """
    if not lock_path.exists():
        return LockCheck(lock_path, False, f"missing: {lock_path}")
    actual_size = lock_path.stat().st_size
    if actual_size != int(expected_size_bytes):
        return LockCheck(
            lock_path, False,
            f"size mismatch: expected {expected_size_bytes} bytes, "
            f"got {actual_size} bytes (someone wrote to the lock)",
        )
    if expected_sha256:
        actual = sha256_of(lock_path)
        if actual != expected_sha256.lower():
            return LockCheck(
                lock_path, False,
                f"sha256 mismatch: expected {expected_sha256[:12]}..., "
                f"got {actual[:12]}... (someone wrote to the lock)",
            )
        return LockCheck(lock_path, True, "ok (size+sha256 match)")
    # Compare mtime at second precision in local time.
    import time
    actual_mtime_struct = time.localtime(lock_path.stat().st_mtime)
    actual_mtime_str = time.strftime("%Y-%m-%d %H:%M:%S", actual_mtime_struct)
    if actual_mtime_str != expected_mtime_str:
        return LockCheck(
            lock_path, False,
            f"mtime mismatch: expected '{expected_mtime_str}', "
            f"got '{actual_mtime_str}' (someone wrote to the lock)",
        )
    return LockCheck(lock_path, True, "ok (size+mtime match)")
