"""Compatibility wrapper: ``python train.py [options]`` ≡ ``python -m src.cli.main train [options]``.

All options are forwarded to the ``train`` sub-command of the main CLI app.
See ``python -m src.cli.main train --help`` for the full option reference.
"""
from __future__ import annotations

import sys

from src.cli.main import app

if __name__ == "__main__":
    # Insert the sub-command name so the root app routes to ``train``
    sys.argv.insert(1, "train")
    app()
