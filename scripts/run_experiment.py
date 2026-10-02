#!/usr/bin/env python
"""Thin wrapper: adds src/ to sys.path then invokes cetacean_call_id.cli.main()."""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from cetacean_call_id.cli import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
