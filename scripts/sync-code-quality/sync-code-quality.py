#!/usr/bin/env python3
"""Compatibility shim for the installed `sync-code-quality` CLI.

The implementation lives in `sync_code_quality.py` so that
`pyproject.toml` can install it as the `sync-code-quality` console script.
This file keeps the legacy
`python3 scripts/sync-code-quality/sync-code-quality.py ...` invocation
working from a clone.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


def load_sync_code_quality_module():
    """Load the sibling `sync_code_quality.py` implementation module."""
    module_path = Path(__file__).resolve().with_name('sync_code_quality.py')
    spec = importlib.util.spec_from_file_location('sync_code_quality', module_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f'Cannot load sync implementation: {module_path}')
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


if __name__ == '__main__':
    raise SystemExit(load_sync_code_quality_module().main())
