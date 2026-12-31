#!/usr/bin/env python3
"""Compatibility shim for the installed `format-md` CLI.

The implementation lives in `format_md.py` so that `pyproject.toml` can
install it as the `format-md` console script. This file keeps the legacy
`python3 scripts/format-markdown/format-md.py ...` invocation working.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


def load_format_md_module():
    """Load the sibling `format_md.py` implementation module."""
    module_path = Path(__file__).resolve().with_name('format_md.py')
    spec = importlib.util.spec_from_file_location('format_md', module_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f'Cannot load formatter implementation: {module_path}')
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


if __name__ == '__main__':
    raise SystemExit(load_format_md_module().main())
