#!/usr/bin/env python3
"""Compatibility shim for the installed `init-editorconfig` CLI.

The implementation lives in the `init_editorconfig` package so that
`pyproject.toml` can install it as the `init-editorconfig` console script
and package the `.editorconfig` template copy with it. This file keeps
the legacy `python3 scripts/init-editorconfig/init-editorconfig.py ...`
invocation working from a clone.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from init_editorconfig import main  # noqa: E402

if __name__ == '__main__':
    raise SystemExit(main())
