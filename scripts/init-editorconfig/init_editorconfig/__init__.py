#!/usr/bin/env python3
"""Install the thin consumer ``.editorconfig`` template once.

Copies ``shared/templates/.editorconfig`` from this repository to the
destination root only when no ``.editorconfig`` exists there yet. An
existing file is never overwritten: after installation the file is
consumer-owned, so local severity overrides and path sections are safe.

Usage (installed CLI):
    init-editorconfig [--source PATH] [--dest PATH] [--check | --dry-run]

Legacy script form (same behavior):
    python3 scripts/init-editorconfig/init-editorconfig.py [--source PATH] [--dest PATH]

Template resolution: an explicit ``--source`` root wins. Without it, a
clone layout (``shared/templates/.editorconfig`` above this file) is used
when present, otherwise the template copy packaged with the installed
CLI is used.
"""

from __future__ import annotations

import argparse
import sys
from importlib import resources
from pathlib import Path


TEMPLATE_RELATIVE_PATH = "shared/templates/.editorconfig"
PACKAGED_TEMPLATE_NAME = "template.editorconfig"


def _read_template_file(template_file: Path) -> bytes | None:
    try:
        return template_file.read_bytes()
    except OSError as error:
        print(f"error: could not read template {template_file}: {error}", file=sys.stderr)
        return None


def _find_clone_template() -> Path | None:
    for parent in Path(__file__).resolve().parents:
        candidate = parent / TEMPLATE_RELATIVE_PATH
        if candidate.is_file():
            return candidate
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source", type=Path, default=None,
        help="source repository root (default: auto-detect the repository layout, else use the packaged template)")
    parser.add_argument(
        "--dest", type=Path, default=None,
        help="consumer repository root that receives .editorconfig (default: current directory)")
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument(
        "--check", action="store_true",
        help="verify the destination .editorconfig matches the template; write nothing; "
             "exit 1 when missing or different (consumer edits after install will differ)")
    mode_group.add_argument(
        "--dry-run", action="store_true",
        help="report what would be installed; write nothing")
    arguments = parser.parse_args(argv)

    dest_root = arguments.dest.resolve() if arguments.dest is not None else Path.cwd()

    dest_file = dest_root / ".editorconfig"
    template_bytes: bytes | None = None
    template_origin = ""
    if arguments.source is not None:
        template_file = arguments.source.resolve() / TEMPLATE_RELATIVE_PATH
        if not template_file.is_file():
            print(f"error: template not found: {template_file}", file=sys.stderr)
            return 1
        template_origin = str(template_file)
        template_bytes = _read_template_file(template_file)
    else:
        clone_template = _find_clone_template()
        if clone_template is not None:
            template_origin = str(clone_template)
            template_bytes = _read_template_file(clone_template)
        else:
            packaged_template = resources.files("init_editorconfig").joinpath(PACKAGED_TEMPLATE_NAME)
            if not packaged_template.is_file():
                print("error: template not found: no repository layout above this file and no packaged template.", file=sys.stderr)
                return 1
            with resources.as_file(packaged_template) as packaged_path:
                template_origin = str(packaged_path)
                template_bytes = _read_template_file(packaged_path)
    if template_bytes is None:
        return 1

    if arguments.check:
        if not dest_file.is_file():
            print(f"check failed: no .editorconfig at {dest_file} (not installed yet).")
            return 1
        try:
            dest_bytes = dest_file.read_bytes()
        except OSError as error:
            print(f"error: could not read {dest_file}: {error}", file=sys.stderr)
            return 1
        if dest_bytes == template_bytes:
            print(f"check passed: {dest_file} matches the template.")
            return 0
        print(f"check failed: {dest_file} differs from the template "
              "(expected after consumer edits; the installed file is consumer-owned).")
        return 1

    if dest_file.exists():
        print(f".editorconfig already exists at {dest_file}; leaving it unchanged.")
        print("To adopt the template anyway, move the existing file aside and re-run.")
        return 0

    if arguments.dry_run:
        print(f"dry run: would install {dest_file} from {template_origin}.")
        return 0

    if dest_root.exists() and not dest_root.is_dir():
        print(f"error: destination is not a directory: {dest_root}", file=sys.stderr)
        return 1

    try:
        dest_file.parent.mkdir(parents=True, exist_ok=True)
        # Exclusive create: never overwrite a file that appeared since the
        # existence check above.
        with dest_file.open("xb") as dest_handle:
            dest_handle.write(template_bytes)
    except FileExistsError:
        if dest_file.is_file():
            print(f".editorconfig already exists at {dest_file}; leaving it unchanged.")
            return 0
        print(f"error: could not install {dest_file}: destination path already exists", file=sys.stderr)
        return 1
    except OSError as error:
        print(f"error: could not install {dest_file}: {error}", file=sys.stderr)
        return 1
    print(f"installed {dest_file} from {template_origin}.")
    print("Next steps:")
    print("  1. Review the formatting and naming rules; adjust them for this repository.")
    print("  2. Add consumer severity overrides (dotnet_diagnostic.*.severity) as needed.")
    print("  3. Add path-specific sections below the template sections when a local exemption is required.")
    print("  4. Commit the file; later edits to it are local and are not overwritten by sync.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
