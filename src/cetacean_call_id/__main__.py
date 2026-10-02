"""Entrypoint for ``python -m cetacean_call_id``.

Dispatches to the productized CLI in ``cli_commands.py``. The original
research CLI (``cli.py`` / ``scripts/run_experiment.py``) is preserved
unchanged for backwards compatibility with the locked experiments.
"""
from __future__ import annotations

import sys

from .cli_commands import main


if __name__ == "__main__":
    sys.exit(main())
