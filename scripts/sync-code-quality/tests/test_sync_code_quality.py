#!/usr/bin/env python3
"""Tests for the sync-code-quality CLI against a plain-directory fake source repo."""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SYNC_SCRIPT = Path(__file__).resolve().parents[1] / "sync-code-quality.py"
SYNC_MODULE = Path(__file__).resolve().parents[1] / "sync_code_quality.py"
LOCK_FILE_NAME = ".code-quality.lock"

SOURCE_FILES = {
    "AGENTS.md": "# Global instructions\n",
    "scripts/format-md.py": "#!/usr/bin/env python3\n# fake formatter\n",
    ".kilo/skills/coding-architecture-conventions/SKILL.md": "# Conventions\n",
    ".kilo/skills/vscode-workflow/SKILL.md": "# VS Code workflow\n",
    ".kilo/skills/markdown-formatting/SKILL.md": "# Markdown formatting\n",
    ".kilo/skills/dotnet-nuget-usage/SKILL.md": "# NuGet usage\n",
    ".kilo/skills/code-quality-sync/SKILL.md": "# Code-quality sync\n",
    ".kilo/skills/address-pr-comments/SKILL.md": "# Address PR comments\n",
    ".kilo/skills/clean-architecture-check/SKILL.md": "# Clean Architecture check\n",
    ".kilo/skills/create-pull-request/SKILL.md": "# Create pull request\n",
    ".kilo/skills/data-isolation-check/SKILL.md": "# Data isolation check\n",
    ".kilo/skills/kilo-browser-automation/SKILL.md": "# Kilo browser automation\n",
    ".kilo/skills/manual-gui-testing/SKILL.md": "# Manual GUI testing\n",
    ".kilo/skills/memory-maintenance/SKILL.md": "# Memory maintenance\n",
    ".kilo/skills/system-map/SKILL.md": "# System map\n",
    ".kilo/skills/troubleshooting/SKILL.md": "# Troubleshooting\n",
    ".kilo/skills/muse-image-generation/SKILL.md": "# Muse Image generation\n",
    ".kilo/skills/verify-before-fix/SKILL.md": "# Verify before fix\n",
    ".kilo/skills/tdd-change/SKILL.md": "# TDD change\n",
    ".kilo/skills/mandatory-completion/SKILL.md": "# Mandatory completion\n",
    ".kilo/skills/research-before-building/SKILL.md": "# Research before building\n",
    ".kilo/skills/explaining-with-diagrams/SKILL.md": "# Explaining with diagrams\n",
    ".kilo/rules/instructions/bash.instructions.md": "# Bash instructions\n",
    ".kilo/rules/instructions/python.instructions.md": "# Python instructions\n",
    ".kilo/command/address-pr-comments.md": "# Address PR comments command\n",
    ".kilo/command/audit-current-repository.md": "# Audit current repository\n",
    ".kilo/command/audit-local-change.md": "# Audit local change\n",
    ".kilo/command/audit-pr-change.md": "# Audit PR change\n",
    ".kilo/command/audit-staged-change.md": "# Audit staged change\n",
    ".kilo/command/generate-commit-message.md": "# Generate commit message\n",
    ".kilo/rules/instructions/csharp.instructions.md": "# C# instructions\n",
    ".kilo/rules/instructions/documentation.instructions.md": "# Documentation instructions\n",
    ".kilo/rules/instructions/dotnet-performance.instructions.md": "# .NET performance\n",
    ".kilo/rules/instructions/security.instructions.md": "# Security instructions\n",
    "scripts/quality/coverage-policy.json": '{"overall": {}}\n',
}


def run_sync(source: Path, dest: Path, *extra_args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [
            sys.executable,
            str(SYNC_SCRIPT),
            "--source",
            str(source),
            "--dest",
            str(dest),
            *extra_args,
        ],
        capture_output=True,
        text=True,
    )


class SyncCodeQualityTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        root = Path(self.temp_dir.name)
        self.source = root / "source"
        self.dest = root / "dest"
        self.dest.mkdir()

        shared = self.source / "shared"
        for relative_path, content in SOURCE_FILES.items():
            source_file = shared / relative_path
            source_file.parent.mkdir(parents=True, exist_ok=True)
            source_file.write_text(content, encoding="utf-8")
        manifest = shared / "sync-manifest.txt"
        manifest.write_text("\n".join(sorted(SOURCE_FILES)) + "\n", encoding="utf-8")

    def test_sync_into_empty_dest_creates_files_and_lock(self) -> None:
        # Arrange: source and empty dest from setUp.

        # Act
        result = run_sync(self.source, self.dest)

        # Assert
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        for relative_path, content in SOURCE_FILES.items():
            synced_file = self.dest / relative_path
            self.assertTrue(synced_file.exists(), relative_path)
            self.assertEqual(synced_file.read_text(encoding="utf-8"), content)

        lock = json.loads((self.dest / LOCK_FILE_NAME).read_text(encoding="utf-8"))
        self.assertIn("ref", lock)
        expected_hashes = {
            relative_path: hashlib.sha256(content.encode("utf-8")).hexdigest()
            for relative_path, content in SOURCE_FILES.items()
        }
        self.assertEqual(lock["files"], expected_hashes)

    def test_resync_is_idempotent(self) -> None:
        # Arrange
        first_result = run_sync(self.source, self.dest)
        self.assertEqual(first_result.returncode, 0, first_result.stdout + first_result.stderr)

        # Act
        second_result = run_sync(self.source, self.dest)

        # Assert
        self.assertEqual(second_result.returncode, 0, second_result.stdout + second_result.stderr)
        for relative_path, content in SOURCE_FILES.items():
            self.assertEqual((self.dest / relative_path).read_text(encoding="utf-8"), content)

    def test_locally_modified_file_blocks_sync_unless_forced(self) -> None:
        # Arrange
        first_result = run_sync(self.source, self.dest)
        self.assertEqual(first_result.returncode, 0, first_result.stdout + first_result.stderr)
        modified_path = self.dest / "scripts/format-md.py"
        modified_path.write_text("# locally edited\n", encoding="utf-8")

        # Act
        blocked_result = run_sync(self.source, self.dest)

        # Assert
        self.assertEqual(blocked_result.returncode, 2)
        self.assertIn("scripts/format-md.py", blocked_result.stdout + blocked_result.stderr)
        self.assertEqual(modified_path.read_text(encoding="utf-8"), "# locally edited\n")

        # Act again with --force
        forced_result = run_sync(self.source, self.dest, "--force")

        # Assert
        self.assertEqual(forced_result.returncode, 0, forced_result.stdout + forced_result.stderr)
        self.assertEqual(
            modified_path.read_text(encoding="utf-8"),
            SOURCE_FILES["scripts/format-md.py"],
        )

    def test_check_passes_after_sync_and_fails_after_tampering(self) -> None:
        # Arrange
        first_result = run_sync(self.source, self.dest)
        self.assertEqual(first_result.returncode, 0, first_result.stdout + first_result.stderr)

        # Act
        clean_check = run_sync(self.source, self.dest, "--check")

        # Assert
        self.assertEqual(clean_check.returncode, 0, clean_check.stdout + clean_check.stderr)

        # Arrange: tamper with one synced file.
        (self.dest / "scripts/quality/coverage-policy.json").write_text(
            '{"tampered": true}\n', encoding="utf-8"
        )

        # Act
        drift_check = run_sync(self.source, self.dest, "--check")

        # Assert
        self.assertEqual(drift_check.returncode, 1)
        self.assertIn(
            "scripts/quality/coverage-policy.json",
            drift_check.stdout + drift_check.stderr,
        )

    def test_unsafe_manifest_entries_are_rejected(self) -> None:
        manifest = self.source / "shared" / "sync-manifest.txt"
        for unsafe_entry in ("../evil.txt", "/absolute/evil.txt", "..\\evil.txt"):
            manifest.write_text(unsafe_entry + "\n", encoding="utf-8")
            result = run_sync(self.source, self.dest)
            self.assertEqual(result.returncode, 2, unsafe_entry)
            self.assertIn("unsafe manifest entry", result.stdout + result.stderr)

    def test_bom_manifest_first_entry_is_not_poisoned(self) -> None:
        manifest = self.source / "shared" / "sync-manifest.txt"
        first = sorted(SOURCE_FILES)[0]
        manifest.write_bytes(b"\xef\xbb\xbf" + manifest.read_bytes())
        result = run_sync(self.source, self.dest, "--dry-run")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn(first, result.stdout)

    def test_symlinked_dest_file_is_refused(self) -> None:
        outside = self.dest.parent / "outside-target.txt"
        outside.write_text("outside\n", encoding="utf-8")
        target_rel = sorted(SOURCE_FILES)[0]
        dest_file = self.dest / target_rel
        dest_file.parent.mkdir(parents=True, exist_ok=True)
        try:
            dest_file.symlink_to(outside)
        except (NotImplementedError, OSError) as error:
            self.skipTest(f"Symlinks unavailable: {error}")
        result = run_sync(self.source, self.dest, "--force")
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertEqual(outside.read_text(encoding="utf-8"), "outside\n")

    def test_nonexistent_pinned_ref_in_git_source_fails(self) -> None:
        subprocess.run(
            ["git", "init", "-q", str(self.source)],
            check=True, capture_output=True)
        subprocess.run(
            ["git", "-C", str(self.source), "add", "-A"],
            check=True, capture_output=True)
        subprocess.run(
            ["git", "-C", str(self.source), "-c", "user.email=t@example.invalid",
             "-c", "user.name=Test", "commit", "-qm", "initial"],
            check=True, capture_output=True)
        result = run_sync(self.source, self.dest, "--ref", "v9.9.9-nonexistent")
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertEqual(list(self.dest.iterdir()), [])

    def test_bare_run_updates_global_kilo_config(self) -> None:
        # Arrange: the sync tool copied into the fake source at
        # scripts/sync-code-quality/ (its real layout), a fake HOME, and a
        # bare run from inside scripts/sync-code-quality/ with no --dest
        # and no --source.
        script_in_source = self.source / "scripts" / "sync-code-quality" / "sync-code-quality.py"
        script_in_source.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(SYNC_SCRIPT, script_in_source)
        shutil.copyfile(SYNC_MODULE, script_in_source.parent / "sync_code_quality.py")
        fake_home = Path(self.temp_dir.name) / "home"
        env = {**os.environ, "HOME": str(fake_home)}

        # Act
        result = subprocess.run(
            [sys.executable, str(script_in_source)],
            cwd=script_in_source.parent,
            env=env,
            capture_output=True,
            text=True,
        )

        # Assert: AGENTS.md and .kilo/ assets land under ~/.config/kilo with
        # the leading .kilo/ stripped (skills/… not .kilo/skills/…), lock
        # beside them, consumer tooling (scripts/…) is filtered out of global
        # mode, and nothing is dumped into the CWD or source root.
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        global_root = fake_home / ".config" / "kilo"
        for relative_path, content in SOURCE_FILES.items():
            if relative_path != "AGENTS.md" and not relative_path.startswith(".kilo/"):
                self.assertFalse(
                    (global_root / relative_path).exists(),
                    f"global mode must filter out {relative_path}",
                )
                continue
            dest_relative = relative_path.removeprefix(".kilo/")
            synced_file = global_root / dest_relative
            self.assertTrue(synced_file.exists(), relative_path)
            self.assertEqual(synced_file.read_text(encoding="utf-8"), content)
        self.assertTrue((global_root / LOCK_FILE_NAME).is_file())
        self.assertFalse((global_root / ".kilo").exists())
        self.assertFalse((script_in_source.parent / ".kilo").exists())
        self.assertFalse((script_in_source.parent / "scripts").exists())
        self.assertFalse((self.source / "skills").exists())

    def test_dry_run_writes_nothing(self) -> None:
        # Arrange: empty dest from setUp.

        # Act
        result = run_sync(self.source, self.dest, "--dry-run")

        # Assert
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(list(self.dest.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
