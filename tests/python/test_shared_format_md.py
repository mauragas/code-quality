"""Tests for the shipped generic formatter (shared/scripts/format-md.py)
and the coverage gate checker. The shared fork previously had no tests."""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[2]
SHARED_FORMAT_MD = REPO_ROOT / 'shared' / 'scripts' / 'format-md.py'
COVERAGE_CHECKER = REPO_ROOT / 'shared' / 'scripts' / 'quality' / 'check-coverage-summary.py'
COVERAGE_POLICY = REPO_ROOT / 'shared' / 'scripts' / 'quality' / 'coverage-policy.json'


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


shared_format_md = load_module('shared_format_md', SHARED_FORMAT_MD)


class SharedSplitTableRowTests(unittest.TestCase):
    def test_pipes_in_code_spans_escapes_and_links_do_not_split(self) -> None:
        self.assertEqual(
            shared_format_md.split_table_row('| `x|y` | c |'),
            [' `x|y` ', ' c '],
        )
        self.assertEqual(
            shared_format_md.split_table_row(r'| a\|b | c |'),
            [r' a\|b ', ' c '],
        )
        self.assertEqual(
            shared_format_md.split_table_row('| [x|y](https://example.invalid/a|b) | c |'),
            [' [x|y](https://example.invalid/a|b) ', ' c '],
        )

    def test_fence_close_requires_no_info_string(self) -> None:
        pattern = shared_format_md.FENCE_PATTERN
        self.assertFalse(
            shared_format_md.is_fence_closing_line('```python', pattern.match('```python'), '```'))
        self.assertTrue(
            shared_format_md.is_fence_closing_line('```', pattern.match('```'), '```'))
        self.assertFalse(
            shared_format_md.is_fence_closing_line('~~~', pattern.match('~~~'), '```'))

    def test_unwrap_preserves_hard_break(self) -> None:
        result = shared_format_md.unwrap_markdown_paragraphs(['first line  ', 'second line'])
        self.assertEqual(result, ['first line  ', 'second line'])

    def test_display_width_combining_mark_is_zero(self) -> None:
        # 'e' + combining acute accent renders as one column.
        self.assertEqual(shared_format_md.display_width('e\u0301'), 1)


class CoverageGateTests(unittest.TestCase):
    def run_checker(self, summary: dict | None, summary_path: Path | None = None) -> subprocess.CompletedProcess:
        if summary_path is None:
            with tempfile.TemporaryDirectory() as temp_dir:
                summary_file = Path(temp_dir) / 'summary.json'
                summary_file.write_text(json.dumps(summary), encoding='utf-8')
                return self.run_checker(summary, summary_path=summary_file)
        return subprocess.run(
            [sys.executable, str(COVERAGE_CHECKER),
             '--summary', str(summary_path), '--policy', str(COVERAGE_POLICY)],
            capture_output=True, text=True)

    def test_zero_coverage_fails_with_shipped_policy(self) -> None:
        result = self.run_checker({
            'summary': {'linecoverage': 0.0, 'branchcoverage': 0.0},
            'coverage': {'assemblies': []},
        })
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn('Overall line coverage', result.stdout)

    def test_missing_summary_is_exit_2_without_traceback(self) -> None:
        result = self.run_checker(None, summary_path=Path('/nonexistent/summary.json'))
        self.assertEqual(result.returncode, 2)
        self.assertIn('Error:', result.stderr)
        self.assertNotIn('Traceback', result.stderr)

    def test_malformed_summary_is_exit_2(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            bad = Path(temp_dir) / 'bad.json'
            bad.write_text('{"summary": {}}', encoding='utf-8')
            result = self.run_checker(None, summary_path=bad)
        self.assertEqual(result.returncode, 2)
        self.assertNotIn('Traceback', result.stderr)


KILO_SQUAD = REPO_ROOT / 'shared' / 'scripts' / 'agent' / 'kilo_squad.py'
INIT_EDITORCONFIG = REPO_ROOT / 'scripts' / 'init-editorconfig' / 'init-editorconfig.py'
PACKAGED_TEMPLATE = REPO_ROOT / 'scripts' / 'init-editorconfig' / 'init_editorconfig' / 'template.editorconfig'
CANONICAL_TEMPLATE = REPO_ROOT / 'shared' / 'templates' / '.editorconfig'


class KiloSquadTests(unittest.TestCase):
    def test_validates_own_source_repo(self) -> None:
        result = subprocess.run(
            [sys.executable, str(KILO_SQUAD)], capture_output=True, text=True, cwd=REPO_ROOT)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_github_readme_is_not_a_legacy_surface(self) -> None:
        kilo_squad = load_module('kilo_squad_under_test', KILO_SQUAD)
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / '.github').mkdir()
            (root / '.github' / 'README.md').write_text('# Repo\n', encoding='utf-8')
            skills = root / '.kilo' / 'skills' / 'demo'
            skills.mkdir(parents=True)
            (skills / 'SKILL.md').write_text(
                '---\nname: demo\ndescription: Demo skill\n---\n', encoding='utf-8')
            issues = kilo_squad.validate_repo(root)
        self.assertEqual(issues, [])

    def test_custom_agent_passes_when_configured(self) -> None:
        kilo_squad = load_module('kilo_squad_custom', KILO_SQUAD)
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            agent_dir = root / '.kilo' / 'agent'
            agent_dir.mkdir(parents=True)
            (agent_dir / 'specialist.md').write_text(
                '---\nmode: all # primary\ndescription: Custom agent\n---\n', encoding='utf-8')
            skills = root / '.kilo' / 'skills' / 'demo'
            skills.mkdir(parents=True)
            (skills / 'SKILL.md').write_text(
                '---\nname: demo\ndescription: Demo skill\n---\n', encoding='utf-8')
            self.assertTrue(kilo_squad.validate_repo(root))
            self.assertEqual(
                kilo_squad.validate_repo(root, approved_agents=['specialist']), [])

    def test_global_only_repo_validates_against_global_skills(self) -> None:
        kilo_squad = load_module('kilo_squad_global', KILO_SQUAD)
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir) / 'repo'
            root.mkdir()
            global_root = Path(temp_dir) / 'global-kilo'
            skills = global_root / 'skills' / 'demo'
            skills.mkdir(parents=True)
            (skills / 'SKILL.md').write_text(
                '---\nname: demo\ndescription: Demo skill\n---\n', encoding='utf-8')
            with mock.patch.dict(os.environ, {'KILO_GLOBAL_CONFIG_DIR': str(global_root)}):
                issues = kilo_squad.validate_repo(root)
        self.assertEqual(issues, [])

    def test_missing_skills_everywhere_still_fails(self) -> None:
        kilo_squad = load_module('kilo_squad_none', KILO_SQUAD)
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir) / 'repo'
            root.mkdir()
            global_root = Path(temp_dir) / 'global-kilo'
            global_root.mkdir()
            with mock.patch.dict(os.environ, {'KILO_GLOBAL_CONFIG_DIR': str(global_root)}):
                issues = kilo_squad.validate_repo(root)
        self.assertTrue(any('missing Kilo skills directory' in issue for issue in issues))


class InitEditorconfigTests(unittest.TestCase):
    def run_init(self, dest: Path, *extra: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(INIT_EDITORCONFIG), '--dest', str(dest), *extra],
            capture_output=True, text=True)

    def test_dry_run_and_check(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            dest = Path(temp_dir)
            dry = self.run_init(dest, '--dry-run')
            self.assertEqual(dry.returncode, 0, dry.stdout + dry.stderr)
            self.assertFalse((dest / '.editorconfig').exists())

            missing = self.run_init(dest, '--check')
            self.assertEqual(missing.returncode, 1)

            install = self.run_init(dest)
            self.assertEqual(install.returncode, 0, install.stdout + install.stderr)
            self.assertTrue((dest / '.editorconfig').is_file())

            check = self.run_init(dest, '--check')
            self.assertEqual(check.returncode, 0, check.stdout + check.stderr)

    def test_packaged_template_matches_canonical_template(self) -> None:
        self.assertEqual(PACKAGED_TEMPLATE.read_bytes(), CANONICAL_TEMPLATE.read_bytes())

    def test_dest_is_a_file_is_clean_error(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            dest_file = Path(temp_dir) / 'not-a-directory'
            dest_file.write_text('x', encoding='utf-8')
            result = self.run_init(dest_file)
        self.assertEqual(result.returncode, 1)
        self.assertIn('error:', result.stderr)
        self.assertNotIn('Traceback', result.stderr)


if __name__ == '__main__':
    unittest.main()
