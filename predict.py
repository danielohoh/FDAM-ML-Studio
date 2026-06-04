"""Compatibility wrapper: ``python predict.py [options]`` ≡ ``python -m src.cli.main predict [options]``.

All options are forwarded to the ``predict`` sub-command of the main CLI app.
See ``python -m src.cli.main predict --help`` for the full option reference.
"""
from __future__ import annotations

import sys

from src.cli.main import app

if __name__ == "__main__":
    # Insert the sub-command name so the root app routes to ``predict``
    sys.argv.insert(1, "predict")
    app()
