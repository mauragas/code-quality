#!/usr/bin/env python3
"""Sync pinned shared code-quality assets into a consumer repository.

Reads ``shared/sync-manifest.txt`` from the source repository, copies each
listed file from ``shared/<path>`` to ``<dest>/<path>``, and records the
synced content hashes in ``<dest>/.code-quality.lock``.

A destination file that differs from the content recorded in the lock file
counts as a local modification. Sync refuses to overwrite locally modified
files (exit 2, listing them) unless ``--force`` is given.

Usage (installed CLI):
    sync-code-quality [--ref TAG_OR_SHA] [--source PATH]
                      [--dest PATH] [--check] [--dry-run] [--force]

Legacy script form (same behavior):
    python3 scripts/sync-code-quality/sync-code-quality.py [--ref TAG_OR_SHA] [--source PATH]
                                                           [--dest PATH] [--check] [--dry-run] [--force]

Without ``--source``, the source repository root is auto-detected from a
clone layout above this file. The installed CLI has no clone layout, so
pass ``--source`` explicitly there.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path, PurePosixPath


LOCK_FILE_NAME = ".code-quality.lock"
MANIFEST_RELATIVE_PATH = "shared/sync-manifest.txt"
GLOBAL_KILO_CONFIG_RELATIVE_PATH = Path(".config") / "kilo"


def dest_relative_path(relative_path: str, *, global_dest: bool) -> str:
    """Map a manifest path to its path under the destination root.

    Consumer destinations (explicit ``--dest``) mirror the ``shared/``
    layout, so ``.kilo/skills/x/SKILL.md`` lands at ``<dest>/.kilo/skills/…``.
    The default destination is the global Kilo config directory
    (``~/.config/kilo``), which itself plays the role of a ``.kilo``
    directory — there the leading ``.kilo/`` segment is stripped so skills
    land at ``~/.config/kilo/skills/…``, where Kilo discovers them.
    """
    if global_dest:
        return relative_path.removeprefix(".kilo/")
    return relative_path


def run_git(source_root: Path, *arguments: str) -> str | None:
    """Run a git command in the source root; return stripped stdout or None."""
    try:
        result = subprocess.run(
            ["git", "-C", str(source_root), *arguments],
            capture_output=True,
            text=True,
        )
    except OSError:
        return None
    if result.returncode != 0:
        return None
    return result.stdout.strip()


def resolve_default_source_root() -> Path | None:
    """Return the repository root above this file, or None outside a clone."""
    for parent in Path(__file__).resolve().parents:
        if (parent / MANIFEST_RELATIVE_PATH).is_file():
            return parent
    return None


def resolve_default_ref(source_root: Path) -> str:
    """Return the latest ``v*`` tag in the source repo, or ``HEAD``."""
    latest_tag = run_git(source_root, "tag", "--list", "v*", "--sort=-v:refname")
    if latest_tag:
        return latest_tag.splitlines()[0].strip()
    return "HEAD"


def resolve_source_sha(source_root: Path, ref: str) -> str | None:
    """Return the commit SHA for ``ref`` when the source is a git repository."""
    return run_git(source_root, "rev-parse", f"{ref}^{{commit}}")


def is_git_repository(source_root: Path) -> bool:
    """Return True when the source root looks like a git working tree."""
    return (source_root / ".git").exists()


def read_source_bytes(
    source_root: Path,
    ref: str,
    relative_path: str,
    require_ref: bool = False,
) -> bytes | None:
    """Read a file from the source at ``ref``, falling back to the working tree.

    ``relative_path`` is relative to the source root (for example
    ``shared/scripts/format-md.py``). When ``require_ref`` is set (an explicit
    ``--ref`` or a resolved tag was requested from a git source), a failed
    ``git show`` is a hard error: silently falling back to whatever happens
    to be in the working tree would defeat the pinned-ref guarantee while
    the lock file claims a pin. Plain-directory sources (no git) and
    unpinned HEAD reads fall back to disk, loudly.
    """
    if is_git_repository(source_root):
        try:
            result = subprocess.run(
                ["git", "-C", str(source_root), "show", f"{ref}:{relative_path}"],
                capture_output=True,
            )
        except OSError:
            result = None
        if result is not None and result.returncode == 0:
            return result.stdout
        if require_ref:
            raise ValueError(
                f"could not read '{relative_path}' at pinned ref '{ref}' from git "
                f"(is the tag/SHA valid and is this a full clone?)")
        print(
            f"warning: falling back to working tree for '{relative_path}' "
            f"(git ref '{ref}' unreadable)",
            file=sys.stderr,
        )

    disk_path = source_root / relative_path
    if disk_path.is_file():
        return disk_path.read_bytes()
    return None


def read_source_mode(source_root: Path, ref: str, relative_path: str) -> int:
    """Return the file mode at ``ref`` (git ls-tree), else from disk, else 0o644."""
    if is_git_repository(source_root):
        tree_entry = run_git(source_root, "ls-tree", ref, "--", relative_path)
        if tree_entry:
            mode_text = tree_entry.split()[0]
            if mode_text == "100755":
                return 0o755
            if mode_text == "100644":
                return 0o644
    disk_path = source_root / relative_path
    if disk_path.is_file():
        return disk_path.stat().st_mode & 0o777
    return 0o644


def read_manifest(source_root: Path, ref: str, require_ref: bool = False) -> list[str]:
    """Return the validated manifest entries from ``shared/sync-manifest.txt``."""
    manifest_bytes = read_source_bytes(source_root, ref, MANIFEST_RELATIVE_PATH, require_ref=require_ref)
    if manifest_bytes is None:
        raise ValueError(
            f"manifest not found: {source_root / MANIFEST_RELATIVE_PATH} "
            f"(also tried git ref '{ref}')")

    entries = []
    # utf-8-sig strips a BOM so the first entry is not poisoned by '\ufeff'.
    for line_number, raw_line in enumerate(
            manifest_bytes.decode("utf-8-sig").splitlines(), start=1):
        entry = raw_line.strip()
        if not entry or entry.startswith("#"):
            continue
        parsed = PurePosixPath(entry)
        if parsed.is_absolute() or ".." in parsed.parts or "\\" in entry:
            raise ValueError(
                f"unsafe manifest entry on line {line_number}: {entry!r} "
                "(entries must be repository-relative POSIX paths without '..' or backslashes)")
        entries.append(entry)
    return entries


def load_lock(dest_root: Path) -> dict[str, str]:
    """Return the recorded file hashes from the destination lock file."""
    lock_path = dest_root / LOCK_FILE_NAME
    if not lock_path.is_file():
        return {}
    try:
        lock_document = json.loads(lock_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        # Corrupt locks fail safe (every dest file looks locally modified),
        # but say so instead of silently discarding the lock.
        print(f"warning: ignoring unreadable lock file {lock_path}: {error}", file=sys.stderr)
        return {}
    files = lock_document.get("files", {})
    if not isinstance(files, dict):
        print(f"warning: lock file {lock_path} has no 'files' object; ignoring it", file=sys.stderr)
        return {}
    return {str(path): str(digest) for path, digest in files.items()}


def sha256_hex(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def find_local_modifications(
    dest_root: Path,
    locked_hashes: dict[str, str],
    source_contents: dict[str, bytes],
    *,
    global_dest: bool = False,
) -> list[str]:
    """Return synced paths whose destination content has local modifications.

    A file counts as locally modified when it exists in the destination,
    differs from the incoming source content, and either has no lock entry
    (a pre-existing consumer file) or its current hash differs from the
    hash recorded in the lock file.
    """
    conflicts = []
    for relative_path, source_content in source_contents.items():
        dest_file = dest_root / dest_relative_path(relative_path, global_dest=global_dest)
        if dest_file.is_symlink():
            conflicts.append(relative_path)
            continue
        if not dest_file.is_file():
            continue
        dest_content = dest_file.read_bytes()
        if dest_content == source_content:
            continue
        locked_hash = locked_hashes.get(relative_path)
        if locked_hash is None or sha256_hex(dest_content) != locked_hash:
            conflicts.append(relative_path)
    return conflicts


def resolve_dest_file(dest_root: Path, relative_path: str) -> Path:
    """Resolve a destination path and assert it stays inside ``dest_root``.

    Refuses symlinked destination files and any path (including through
    symlinked parent directories) that resolves outside the destination
    tree, so a crafted manifest or a linked consumer checkout cannot be
    used to write outside the consumer root.
    """
    dest_file = dest_root / relative_path
    if dest_file.is_symlink():
        raise ValueError(f"destination is a symlink, refusing to write through it: {dest_file}")
    resolved_root = dest_root.resolve()
    resolved_parent = dest_file.parent.resolve()
    if resolved_parent != resolved_root and resolved_root not in resolved_parent.parents:
        raise ValueError(
            f"destination path escapes the destination root: {relative_path!r} -> {resolved_parent}")
    return dest_file


def write_synced_file(
    source_root: Path,
    dest_root: Path,
    relative_path: str,
    content: bytes,
    mode: int | None = None,
    *,
    global_dest: bool = False,
) -> None:
    """Write one synced file atomically, preserving the source file mode."""
    dest_file = resolve_dest_file(
        dest_root, dest_relative_path(relative_path, global_dest=global_dest))
    dest_file.parent.mkdir(parents=True, exist_ok=True)
    if mode is None:
        mode = read_source_mode(source_root, "HEAD", f"shared/{relative_path}")
    temp_file = dest_file.parent / f".{dest_file.name}.sync-tmp-{os.getpid()}"
    try:
        temp_file.write_bytes(content)
        temp_file.chmod(mode)
        os.replace(temp_file, dest_file)
    finally:
        if temp_file.exists():
            temp_file.unlink()


def check_dest_matches_source(
    dest_root: Path,
    source_contents: dict[str, bytes],
    *,
    global_dest: bool = False,
) -> list[str]:
    """Return drifted paths whose destination content differs from the source."""
    drift = []
    for relative_path, source_content in source_contents.items():
        dest_file = dest_root / dest_relative_path(relative_path, global_dest=global_dest)
        if dest_file.is_symlink() or not dest_file.is_file() or dest_file.read_bytes() != source_content:
            drift.append(relative_path)
    return drift


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--ref", default=None,
        help="tag or SHA in the source repo (default: latest v* tag, else HEAD)")
    parser.add_argument(
        "--source", type=Path, default=None,
        help="source repository root (default: auto-detect from a clone layout; required for the installed CLI)")
    parser.add_argument(
        "--dest", type=Path, default=None,
        help="consumer repository root "
        "(default: global Kilo config directory ~/.config/kilo, "
        "AGENTS.md and .kilo/ assets only)")
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument(
        "--check", action="store_true",
        help="verify the destination matches the source; write nothing; exit 1 on drift")
    mode_group.add_argument(
        "--dry-run", action="store_true",
        help="print the planned copies; write nothing")
    parser.add_argument(
        "--force", action="store_true",
        help="overwrite locally modified destination files")
    arguments = parser.parse_args(argv)
    if arguments.force and (arguments.check or arguments.dry_run):
        parser.error("--force cannot be combined with --check or --dry-run")

    if arguments.source is not None:
        source_root = arguments.source.resolve()
    else:
        detected_source_root = resolve_default_source_root()
        if detected_source_root is None:
            print(
                "error: could not auto-detect the source repository "
                "(no shared/sync-manifest.txt found above this script); pass --source PATH",
                file=sys.stderr,
            )
            return 2
        source_root = detected_source_root
    # Default destination is the global Kilo config directory, so a bare
    # run refreshes the maintainer's own Kilo installation (~/.config/kilo)
    # instead of dumping assets into whatever CWD the caller happens to be
    # in. Consumers syncing into their own repo pass --dest explicitly.
    global_dest = arguments.dest is None
    dest_root = (
        (Path.home() / GLOBAL_KILO_CONFIG_RELATIVE_PATH).resolve()
        if global_dest
        else arguments.dest.resolve()
    )
    ref = arguments.ref or resolve_default_ref(source_root)
    # An explicit --ref (or a resolved v* tag) against a git source is a pin:
    # unreadable refs are hard errors, never silent working-tree fallbacks.
    require_ref = is_git_repository(source_root) and (arguments.ref is not None or ref != "HEAD")
    if is_git_repository(source_root) and not require_ref:
        print(f"syncing from source working tree at ref '{ref}' (no pinned tag requested)", file=sys.stderr)

    try:
        manifest_entries = read_manifest(source_root, ref, require_ref=require_ref)
    except ValueError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    source_contents: dict[str, bytes] = {}
    source_modes: dict[str, int] = {}
    for relative_path in manifest_entries:
        try:
            content = read_source_bytes(source_root, ref, f"shared/{relative_path}", require_ref=require_ref)
            source_rel = f"shared/{relative_path}"
            if content is None:
                content = read_source_bytes(
                    source_root, ref, f"shared/templates/{relative_path}", require_ref=require_ref)
                source_rel = f"shared/templates/{relative_path}"
        except ValueError as error:
            print(f"error: {error}", file=sys.stderr)
            return 2
        if content is None:
            print(
                f"error: manifest entry has no source file: shared/{relative_path} "
                f"(also tried shared/templates/{relative_path})",
                file=sys.stderr,
            )
            return 2
        source_contents[relative_path] = content
        source_modes[relative_path] = read_source_mode(source_root, ref, source_rel)

    if global_dest:
        # Global mode refreshes only what Kilo loads from the global config
        # directory: AGENTS.md and the .kilo/ asset tree (skills, commands,
        # rules). Consumer tooling under scripts/, workflows/, etc. belongs
        # in consumer repos via an explicit --dest, not in ~/.config/kilo.
        source_contents = {
            relative_path: content
            for relative_path, content in source_contents.items()
            if relative_path == "AGENTS.md" or relative_path.startswith(".kilo/")
        }
        source_modes = {
            relative_path: mode
            for relative_path, mode in source_modes.items()
            if relative_path in source_contents
        }

    # Files recorded in an earlier lock but no longer in the manifest are
    # orphans: they are left untouched but reported, since sync never deletes.
    locked_hashes_for_orphans = load_lock(dest_root)
    orphaned_paths = sorted(set(locked_hashes_for_orphans) - set(source_contents))
    if orphaned_paths:
        print("warning: previously synced file(s) no longer in the manifest "
              "(left untouched; delete manually if obsolete):", file=sys.stderr)
        for relative_path in orphaned_paths:
            print(f"  - {relative_path}", file=sys.stderr)

    if arguments.check:
        drift = check_dest_matches_source(dest_root, source_contents, global_dest=global_dest)
        if drift:
            print("drift detected; destination differs from the source at the pinned ref:")
            for relative_path in drift:
                print(f"  - {relative_path}")
            return 1
        print(f"check passed: destination matches source at ref '{ref}' "
              f"({len(source_contents)} file(s)).")
        return 0

    if arguments.dry_run:
        print(f"dry run against ref '{ref}': would sync {len(source_contents)} file(s):")
        for relative_path in source_contents:
            print(f"  - {relative_path}")
        return 0

    conflicts = find_local_modifications(
        dest_root, locked_hashes_for_orphans, source_contents, global_dest=global_dest)
    if conflicts and not arguments.force:
        print("refusing to overwrite locally modified file(s); "
              "re-run with --force to overwrite:")
        for relative_path in conflicts:
            print(f"  - {relative_path}")
        return 2

    dest_root.mkdir(parents=True, exist_ok=True)
    try:
        for relative_path, content in source_contents.items():
            write_synced_file(source_root, dest_root, relative_path, content,
                              mode=source_modes[relative_path], global_dest=global_dest)
    except ValueError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    lock_document = {
        "ref": ref,
        "sourceSha": resolve_source_sha(source_root, ref),
        "files": {
            relative_path: sha256_hex(content)
            for relative_path, content in source_contents.items()
        },
    }
    lock_path = dest_root / LOCK_FILE_NAME
    lock_path.write_text(json.dumps(lock_document, indent=2, sort_keys=True) + "\n",
                         encoding="utf-8")

    print(f"synced {len(source_contents)} file(s) from ref '{ref}' into {dest_root}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
