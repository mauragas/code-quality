#!/usr/bin/env python3
"""
Markdown formatting automation script.

Applies formatting rules that markdownlint --fix cannot handle:
  - Replaces whitespace-only lines with truly empty lines
  - Aligns markdown table column separators vertically
    - Standardizes Q&A block structure across learning docs and nested learning paths
    - Moves Q&A reference lines below explanations/examples and normalizes their spacing
  - Fixes code block indentation (1-space/3-space → 4-space for C#)
  - Ensures --- separators between Q&A blocks
    - Re-numbers plain numeric questions sequentially per section while preserving explicit labels like Q38/AQ1/PQ1

Then runs markdownlint --fix for all other auto-fixable rules,
and reports any remaining issues that require manual attention.

Usage (installed CLI, run with the working directory inside the target repo):
    format-md
    format-md learning
    format-md learning/security/01-security-and-authentication.md

Legacy script form (same behavior):
    python3 scripts/format-markdown/format-md.py
    python3 scripts/format-markdown/format-md.py learning/security/01-security-and-authentication.md
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import unicodedata
from functools import lru_cache, partial
from pathlib import Path

# Files excluded from Q&A structural formatting (not Q&A format)
README_FILENAME = 'README.md'
EXCLUDED_FROM_QA = {README_FILENAME}
EXCLUDED_QA_PATH_PREFIXES = {'career-and-interviews'}
MARKDOWNLINT_FALLBACK_PACKAGE = 'markdownlint-cli@0.44.0'
SHORT_ANSWER_MARKER = '**Short answer:**'
ANSWER_MARKER = '**Answer:**'
RELATED_LEARNING_PREFIX = 'Related learning:'
OFFICIAL_MICROSOFT_LEARN_PREFIX = 'Official Microsoft Learn:'
GENERAL_DP420_COURSE_LINK = ' | [Course — DP-420T00](https://learn.microsoft.com/en-us/training/courses/dp-420t00)'
GLOBAL_NUMBERING_NOTE = 'Question numbering is preserved globally'
QUESTION_ANCHOR_PREFIX = '<a id="q'
QUESTION_ANCHOR_SUFFIX = '"></a>'
NO_CHANGES_NEEDED_MESSAGE = '  No changes needed.\n'

FENCE_RE = re.compile(r'^\s*(`{3,}|~{3,})')
H3_BOLD_RE = re.compile(r'^###\s+(\d+)\.\s+\*\*(.+?)\*\*\s*$')
ORDERED_LIST_BOLD_RE = re.compile(r'^(\d+)\.\s+\*\*(.+?)\*\*\s*$')
QUESTION_LABEL_RE = re.compile(r'^(?:[A-Z]{0,3}\d+|\d+)(?:\s+\([^)]*\))?$')
CHOICE_LINE_RE = re.compile(r'^\s*[-*]\s+[A-Z]\.\s+')
QUESTION_CAPTURE_RE = re.compile(r'^\*\*(.+?)\*\*\s*$')
QUESTION_REFERENCE_RE = re.compile(r'(?<!\[)\bQ(\d{1,3})\b(?!\]\()')
SEPARATOR_RE = re.compile(r'^---+\s*$')
HEADING_RE = re.compile(r'^#{1,6}\s+')
SECTION_HEADING_RE = re.compile(r'^##\s+')
TABLE_SEPARATOR_RE = re.compile(r'^[\s\-:]+$')
TABLE_ROW_RE = re.compile(r'^\s*\|')
CSHARP_FENCE_LANGS = {'csharp', 'cs', 'c#'}
INLINE_CODE_SPAN_RE = re.compile(r'(`[^`]*`)')
SPLIT_DP420_FILE_RE = re.compile(r'^22[a-e]-dp-420-practice-.*\.md$')
QUESTION_ANCHOR_RE = re.compile(r'<a id="q(\d{1,3})"></a>')
LEARNING_PATH_NAME_RE = re.compile(r'^[a-z0-9-]+$')
LEARNING_MODULE_FILENAME_RE = re.compile(r'^(?P<prefix>\d{2}[a-e]?)-(?P<slug>[a-z0-9-]+)\.md$')
LEARNING_MODULES_HEADING = '## Modules'
LEARNING_NOTES_HEADING = '## Notes'
LEARNING_MODULES_HEADING_ALIASES = {'## Topics': LEARNING_MODULES_HEADING}
LEARNING_LINK_RE = re.compile(r'\]\(\./([^)/]+\.md)\)')
LEARNING_CONNECTOR_TOKENS = {'and', 'or', 'of', 'in', 'to', 'for', 'on', 'vs', 'with'}
LEARNING_TITLE_TOKENS = {
    'api': 'API',
    'apis': 'APIs',
    'ci': 'CI',
    'cqrs': 'CQRS',
    'css': 'CSS',
    'ddd': 'DDD',
    'devops': 'DevOps',
    'dotnet': '.NET',
    'grpc': 'gRPC',
    'http': 'HTTP',
    'https': 'HTTPS',
    'json': 'JSON',
    'jwt': 'JWT',
    'maui': 'MAUI',
    'mongodb': 'MongoDB',
    'nosql': 'NoSQL',
    'orms': 'ORMs',
    'owasp': 'OWASP',
    'redis': 'Redis',
    'rest': 'REST',
    'sdk': 'SDK',
    'sse': 'SSE',
    'sql': 'SQL',
    'topological': 'Topological',
    'websockets': 'WebSockets',
    'xp': 'XP',
}
DP420_SPLIT_GLOBAL_QUESTION_NUMBERS: dict[str, tuple[int, ...]] = {
    '22a-dp-420-practice-design-and-implement-data-models.md': (
        1, 2, 3, 4, 5, 6, 7, 8, 224, 225, 226, 227, 228, 229, 230, 231,
        232, 233, 9, 10, 11, 12, 14, 15, 16, 17, 18, 19, 20, 33, 51, 53,
        54, 56, 59, 61, 62, 63, 64, 71, 72, 73, 74, 78, 80, 93, 95, 96,
        99, 101, 102, 103, 104, 119, 120, 121, 122, 123, 125, 126, 127,
        128, 129, 131, 132, 134, 136, 141, 143, 155, 156, 158, 162, 163,
        164, 165, 170, 171, 172, 174, 179, 203, 204, 205, 206, 207, 208,
        209, 210, 211, 212, 213,
    ),
    '22b-dp-420-practice-design-and-implement-data-distribution.md': (
        13, 21, 22, 249, 250, 251, 252, 253, 254, 255, 256, 257, 258,
        259, 260, 261, 262, 23, 24, 25, 69, 77, 79, 97, 133, 152, 181,
        182, 183, 184, 185, 186, 187,
    ),
    '22c-dp-420-practice-integrate-an-azure-cosmos-db-solution.md': (
        26, 27, 28, 29, 263, 264, 265, 266, 267, 268, 269, 270, 271,
        272, 273, 274, 275, 276, 30, 57, 66, 88, 90, 91, 109, 110, 111,
        130, 154, 159, 168, 188, 189, 190, 191, 192, 193, 194, 195,
    ),
    '22d-dp-420-practice-optimize-an-azure-cosmos-db-solution.md': (
        31, 32, 34, 35, 36, 37, 38, 68, 76, 94, 98, 124, 137, 138, 166,
        167, 177, 178, 196, 197, 198, 199, 200, 201, 202, 277, 278, 279,
        280, 281, 282, 283, 284, 285, 286, 287, 288, 289, 290, 291, 292,
        293, 294, 295, 296, 297, 298, 299, 300,
    ),
    '22e-dp-420-practice-maintain-an-azure-cosmos-db-solution.md': (
        39, 40, 234, 235, 236, 237, 238, 239, 240, 241, 242, 243, 244,
        245, 246, 247, 248, 41, 42, 43, 44, 45, 46, 47, 48, 49, 50, 52,
        55, 58, 60, 65, 67, 70, 75, 81, 82, 83, 84, 85, 86, 87, 89, 92,
        100, 105, 106, 107, 108, 112, 113, 114, 115, 116, 117, 118, 135,
        139, 140, 142, 144, 145, 146, 147, 148, 149, 150, 151, 153, 157,
        160, 161, 169, 173, 175, 176, 180, 214, 215, 216, 217, 218, 219,
        220, 221, 222, 223,
    ),
}


def fix_whitespace_only_lines(text: str) -> str:
    """Replace lines that contain only spaces/tabs with truly empty lines."""
    return re.sub(r'^[ \t]+\r?$', '', text, flags=re.MULTILINE)


def is_stray_closing_brace(line: str) -> bool:
    """Return True when a line looks like a standalone closing brace that likely belongs inside a preceding fence."""
    stripped = line.strip()
    return stripped in {'}', '};', ');', '}}', '}};'}


def skip_blank_lines(lines: list[str], start_index: int) -> int:
    """Return the next index whose line is not blank."""
    index = start_index
    while index < len(lines) and lines[index].strip() == '':
        index += 1
    return index


def collect_following_stray_braces(lines: list[str], start_index: int) -> tuple[list[str], int]:
    """Collect stray closing-brace lines that follow one fence, skipping blank lines first."""
    index = skip_blank_lines(lines, start_index)
    brace_lines = []
    while index < len(lines) and is_stray_closing_brace(lines[index]):
        brace_lines.append(lines[index])
        index += 1
    return brace_lines, index


def fix_stray_closing_braces(text: str) -> str:
    """Move standalone closing-brace lines that appear after a fenced code block back inside that block."""
    lines = text.split('\n')
    result = []
    in_code_block = False
    i = 0

    while i < len(lines):
        line = lines[i]
        if FENCE_RE.match(line):
            if not in_code_block:
                in_code_block = True
                result.append(line)
                i += 1
                continue

            brace_lines, next_index = collect_following_stray_braces(lines, i + 1)
            in_code_block = False

            if brace_lines:
                result.extend(brace_lines)
                result.append(line)
                i = next_index
                continue

            result.append(line)
            i += 1
            continue

        if in_code_block:
            result.append(line)
            i += 1
            continue

        result.append(line)
        i += 1

    return '\n'.join(result)


def display_width(s: str) -> int:
    """Return the visual display width of a string, counting Wide/Fullwidth chars as 2.

    Combining marks count as 0. This is approximate for emoji ZWJ sequences.
    """
    width = 0
    for ch in s:
        if unicodedata.combining(ch):
            continue
        width += 2 if unicodedata.east_asian_width(ch) in ('W', 'F') else 1
    return width


def split_markdown_table_cells(line: str) -> list[str]:
    """Split one Markdown table row into trimmed cell values.

    Pipes inside backtick code spans and escaped pipes (``\\|``) do not split
    cells, so ``| `x|y` | c |`` stays two cells instead of corrupting to three.
    """
    parts: list[str] = []
    current: list[str] = []
    code_tick_run = 0
    bracket_depth = 0
    paren_depth = 0
    after_link_text = False
    index = 0
    text = line.strip()
    while index < len(text):
        ch = text[index]
        if ch == '\\' and index + 1 < len(text):
            current.append(ch)
            current.append(text[index + 1])
            index += 2
            continue
        if ch == '`':
            run_end = index
            while run_end < len(text) and text[run_end] == '`':
                run_end += 1
            run_length = run_end - index
            if code_tick_run == 0:
                code_tick_run = run_length
            elif run_length == code_tick_run:
                code_tick_run = 0
            current.append(text[index:run_end])
            index = run_end
            continue
        if ch == '[' and code_tick_run == 0:
            bracket_depth += 1
            after_link_text = False
        elif ch == ']' and code_tick_run == 0:
            bracket_depth = max(0, bracket_depth - 1)
            after_link_text = bracket_depth == 0
        elif ch == '(' and after_link_text and code_tick_run == 0:
            paren_depth += 1
            after_link_text = False
        elif ch == ')' and paren_depth and code_tick_run == 0:
            paren_depth -= 1
        elif ch == '|' and code_tick_run == 0 and bracket_depth == 0 and paren_depth == 0:
            parts.append(''.join(current))
            current = []
            index += 1
            after_link_text = False
            continue
        current.append(ch)
        index += 1
    parts.append(''.join(current))
    if parts[:1] == ['']:
        parts = parts[1:]
    if parts[-1:] == ['']:
        parts = parts[:-1]
    return parts


def pad_table_rows(rows: list[list[str]], num_cols: int) -> list[list[str]]:
    """Pad each row to the same number of columns."""
    for row in rows:
        row.extend([''] * (num_cols - len(row)))
    return rows


def is_separator_table_row(row: list[str]) -> bool:
    """Return True when one table row is the separator marker row."""
    return all(TABLE_SEPARATOR_RE.match(cell) for cell in row)


def calculate_table_column_widths(rows: list[list[str]]) -> tuple[list[list[str]], list[int]]:
    """Return padded rows and display widths for aligned Markdown table rendering."""
    num_cols = max(len(row) for row in rows)
    padded_rows = pad_table_rows(rows, num_cols)
    col_widths = [1] * num_cols

    for row in padded_rows:
        if is_separator_table_row(row):
            continue
        for i, cell in enumerate(row):
            col_widths[i] = max(col_widths[i], display_width(cell.strip()))

    return padded_rows, [max(width, 3) for width in col_widths]


def format_separator_table_cell(cell: str, width: int) -> str:
    """Render one separator-row cell while preserving alignment markers."""
    if cell.startswith(':') and cell.endswith(':'):
        return ':' + '-' * (width - 2) + ':'
    if cell.startswith(':'):
        return ':' + '-' * (width - 1)
    if cell.endswith(':'):
        return '-' * (width - 1) + ':'
    return '-' * width


def format_content_table_cell(cell: str, width: int) -> str:
    """Render one non-separator table cell padded to one display width."""
    return cell + ' ' * (width - display_width(cell))


def render_aligned_table_row(row: list[str], col_widths: list[int]) -> str:
    """Render one aligned Markdown table row."""
    is_separator_row = is_separator_table_row(row)
    cells = []
    for i, cell in enumerate(row):
        stripped = cell.strip()
        width = col_widths[i]
        if is_separator_row:
            cells.append(format_separator_table_cell(stripped, width))
        else:
            cells.append(format_content_table_cell(stripped, width))
    return '| ' + ' | '.join(cells) + ' |'


def align_table(lines: list) -> list:
    """Reformat markdown table rows so column separators align vertically."""
    rows = [split_markdown_table_cells(line) for line in lines]

    if not rows:
        return lines

    padded_rows, col_widths = calculate_table_column_widths(rows)
    return [render_aligned_table_row(row, col_widths) for row in padded_rows]


def fence_state_after_line(line: str, open_fence: tuple[str, int] | None) -> tuple[bool, tuple[str, int] | None]:
    """Return (is_fence_line, open fence after this line) using the shared fence parser.

    A closing fence must use the same marker character, at least the opening
    length, and carry no info string (CommonMark), so a 4-backtick block
    containing a 3-backtick line, or a ``~~~`` line inside a backtick block,
    does not prematurely close the block -- unlike a naive toggle.
    """
    if open_fence is None:
        fence_info = parse_fence_declaration(line)
        if fence_info is not None:
            return True, fence_info[1]
        return False, None
    if is_matching_fence_close(line, open_fence):
        return True, None
    return False, open_fence


def align_tables_in_text(text: str) -> str:
    """Align markdown tables in text, skipping content inside fenced code blocks."""
    lines = text.split('\n')
    result = []
    table_buffer = []
    open_fence: tuple[str, int] | None = None

    def flush():
        if table_buffer:
            result.extend(align_table(table_buffer))
            table_buffer.clear()

    for line in lines:
        is_fence_line, open_fence = fence_state_after_line(line, open_fence)
        if is_fence_line:
            flush()
            result.append(line)
            continue

        if open_fence is None and TABLE_ROW_RE.match(line):
            table_buffer.append(line)
        else:
            flush()
            result.append(line)

    flush()
    return '\n'.join(result)


def has_repo_root_markers(path: Path) -> bool:
    """Return True when one directory looks like the repository root."""
    return (path / '.git').exists() or (path / '.markdownlint.json').exists()


def is_path_within_root(path: Path, root_path: Path) -> bool:
    """Return True when a resolved path stays inside one trusted root."""
    try:
        path.relative_to(root_path)
        return True
    except ValueError:
        return False


def _discover_markdown_files(root_path: Path) -> tuple[Path, ...]:
    """Return trusted Markdown files beneath one root, excluding symlink escapes.

    Not cached: files created or deleted during a run must be visible to
    later validation calls. Vendor/build directories are excluded.
    """
    trusted_root = root_path.resolve()
    discovered_paths = []
    seen_paths = set()
    excluded_parts = {'node_modules', '.git', 'bin', 'obj', '.venv', 'venv', '__pycache__'}

    for candidate in trusted_root.rglob('*.md'):
        resolved_candidate = candidate.resolve()
        if not resolved_candidate.is_file() or not is_path_within_root(resolved_candidate, trusted_root):
            continue
        if excluded_parts.intersection(resolved_candidate.relative_to(trusted_root).parts):
            continue
        if resolved_candidate in seen_paths:
            continue

        seen_paths.add(resolved_candidate)
        discovered_paths.append(resolved_candidate)

    return tuple(sorted(discovered_paths))


def get_trusted_repo_markdown_path(filepath: Path, repo_root: Path) -> Path:
    """Return the matching Markdown file discovered from the trusted repository root."""
    resolved_path = filepath.resolve()
    trusted_repo_root = repo_root.resolve()

    for trusted_markdown_path in _discover_markdown_files(trusted_repo_root):
        if trusted_markdown_path == resolved_path:
            return trusted_markdown_path

    raise ValueError(f"Markdown formatter requires a repository-managed Markdown file: {resolved_path}")


def validate_managed_markdown_path(filepath: Path, repo_root: Path) -> Path:
    """Resolve and validate one Markdown file path before reading or writing it."""
    resolved_path = filepath.resolve()

    if resolved_path.suffix.lower() != '.md':
        raise ValueError(f"Markdown formatter only supports .md files: {resolved_path}")

    trusted_repo_root = repo_root.resolve()
    if not has_repo_root_markers(trusted_repo_root):
        raise ValueError(f"Markdown file must stay inside a repository checkout: {resolved_path}")

    if not is_path_within_root(resolved_path, trusted_repo_root):
        raise ValueError(f"Markdown file must stay inside the repository root: {resolved_path}")

    if not resolved_path.is_file():
        raise ValueError(f"Markdown formatter requires an existing Markdown file: {resolved_path}")

    return get_trusted_repo_markdown_path(resolved_path, trusted_repo_root)


def rewrite_managed_markdown_file(filepath: Path, repo_root: Path, transform_text) -> bool:
    """Rewrite one trusted Markdown file in place using an already-open file handle."""
    try:
        validated_filepath = validate_managed_markdown_path(filepath, repo_root=repo_root)
        with validated_filepath.open('r+', encoding='utf-8') as managed_markdown_file:
            original = managed_markdown_file.read()
            updated = transform_text(original)
            if updated == original:
                return False

            managed_markdown_file.seek(0)
            managed_markdown_file.write(updated)
            managed_markdown_file.truncate()
            return True
    except (OSError, ValueError) as error:
        # Per-file isolation: one bad file must not abort the run after
        # earlier files were already rewritten.
        print(f"  Skipping {filepath}: {error}")
        return False


def rewrite_managed_markdown_file_with_context(filepath: Path, repo_root: Path, transform_text) -> bool:
    """Rewrite one trusted Markdown file in place using a transform that needs file context."""
    try:
        validated_filepath = validate_managed_markdown_path(filepath, repo_root=repo_root)
        with validated_filepath.open('r+', encoding='utf-8') as managed_markdown_file:
            original = managed_markdown_file.read()
            updated = transform_text(original, validated_filepath, repo_root)
            if updated == original:
                return False

            managed_markdown_file.seek(0)
            managed_markdown_file.write(updated)
            managed_markdown_file.truncate()
            return True
    except (OSError, ValueError) as error:
        # Per-file isolation: one bad file must not abort the run after
        # earlier files were already rewritten.
        print(f"  Skipping {filepath}: {error}")
        return False


def apply_basic_markdown_fixes(original: str) -> str:
    """Apply the basic non-Q&A Markdown formatting fixes."""
    text = fix_whitespace_only_lines(original)
    text = fix_broken_tables(text)
    text = fix_stray_closing_braces(text)
    return align_tables_in_text(text)


def is_azure_cosmos_learning_file(repo_root: Path, filepath: Path) -> bool:
    """Return True when a learning markdown file lives under learning/azure-cosmos-db/."""
    azure_cosmos_dir = (repo_root / 'learning' / 'azure-cosmos-db').resolve()
    try:
        filepath.resolve().relative_to(azure_cosmos_dir)
        return True
    except ValueError:
        return False


def is_dp420_split_practice_file(filepath: Path) -> bool:
    """Return True when one file is a split DP-420 practice-question file."""
    return bool(SPLIT_DP420_FILE_RE.match(filepath.name))


def get_dp420_split_global_question_numbers(filepath: Path) -> tuple[int, ...] | None:
    """Return the authoritative global question-number sequence for one split DP-420 file."""
    return DP420_SPLIT_GLOBAL_QUESTION_NUMBERS.get(filepath.name)


def build_relative_markdown_link(current_filepath: Path, target_filepath: Path, anchor: str) -> str:
    """Build one relative markdown link from a source file to a target file anchor."""
    if current_filepath.resolve() == target_filepath.resolve():
        return f'#{anchor}'

    relative_path = Path(os.path.relpath(target_filepath, current_filepath.parent))
    return f'{relative_path.as_posix()}#{anchor}'


def renumber_dp420_split_questions_locally(text: str, filepath: Path) -> str:
    """Renumber split DP-420 practice questions locally from 1..N within each file."""
    expected_numbers = get_dp420_split_global_question_numbers(filepath)
    if not expected_numbers:
        return text

    lines = text.split('\n')
    result = []
    in_code_block = False
    local_number = 0

    for line in lines:
        if FENCE_RE.match(line):
            in_code_block = not in_code_block
            result.append(line)
            continue

        if in_code_block:
            result.append(line)
            continue

        parsed_question = parse_full_question_line(line)
        if parsed_question is None:
            result.append(line)
            continue

        _, question_text = parsed_question
        local_number += 1
        result.append(f'**{local_number}. {question_text}**')

    return '\n'.join(result)


@lru_cache(maxsize=None)
def build_dp420_question_target_map(repo_root: Path) -> dict[int, Path]:
    """Map global DP-420 question numbers to the split practice files that contain them."""
    azure_cosmos_dir = (repo_root / 'learning' / 'azure-cosmos-db').resolve()
    targets: dict[int, Path] = {}

    for filename, question_numbers in DP420_SPLIT_GLOBAL_QUESTION_NUMBERS.items():
        filepath = (azure_cosmos_dir / filename).resolve()
        if not filepath.is_file():
            continue
        for question_number in question_numbers:
            targets[question_number] = filepath

    return targets


def add_question_anchor_to_line(line: str, global_question_number: int) -> str:
    """Append or refresh the hidden question anchor for one split-practice question line."""
    stripped_line = line.rstrip()
    base_line, _ = split_question_anchor_suffix(stripped_line)
    stripped_base = base_line.strip()
    match = QUESTION_CAPTURE_RE.match(stripped_base)
    if not match:
        return line

    content = match.group(1).strip()
    label, separator, _ = content.partition('. ')
    if not separator or not label.isdigit():
        return line

    return f'{base_line} {QUESTION_ANCHOR_PREFIX}{global_question_number}{QUESTION_ANCHOR_SUFFIX}'


def ensure_dp420_question_anchors(text: str, filepath: Path) -> str:
    """Ensure split DP-420 practice files expose stable global question anchors for cross-links."""
    expected_numbers = get_dp420_split_global_question_numbers(filepath)
    if not expected_numbers:
        return text

    lines = text.split('\n')
    result = []
    in_code_block = False
    question_index = 0

    for line in lines:
        if FENCE_RE.match(line):
            in_code_block = not in_code_block
            result.append(line)
            continue

        if in_code_block:
            result.append(line)
            continue

        if is_question_line(line):
            if question_index >= len(expected_numbers):
                print(f"  Warning: DP-420 split validation for {filepath.name}: found more canonical "
                      f"question lines than the expected {len(expected_numbers)} questions while "
                      "assigning anchors; leaving the line unchanged.")
                result.append(line)
                continue

            global_question_number = expected_numbers[question_index]
            result.append(add_question_anchor_to_line(line, global_question_number))
            question_index += 1
            continue

        result.append(line)

    return '\n'.join(result)


def iter_non_code_lines(text: str) -> list[str]:
    """Return all lines outside fenced code blocks."""
    lines = text.split('\n')
    result = []
    in_code_block = False

    for line in lines:
        if FENCE_RE.match(line):
            in_code_block = not in_code_block
            continue

        if in_code_block:
            continue

        result.append(line)

    return result


def validate_dp420_split_questions(text: str, filepath: Path) -> None:
    """Warn when split DP-420 files do not yet enforce local numbering and exact global anchors.

    Mismatches are warnings, not exceptions: split files are drafted
    incrementally, so a partial file (fewer questions than the canonical
    total) must not abort the whole formatting run. Complete files still
    get every mismatch reported.
    """
    expected_numbers = get_dp420_split_global_question_numbers(filepath)
    if not expected_numbers:
        return

    def warn(message: str) -> None:
        print(f"  Warning: DP-420 split validation for {filepath.name}: {message}")

    non_code_lines = iter_non_code_lines(text)
    question_labels: list[int] = []
    anchor_numbers: list[int] = []

    for line in non_code_lines:
        parsed_question = parse_full_question_line(line)
        if parsed_question is not None:
            label, _ = parsed_question
            if not label.isdigit():
                warn(f"encountered a non-numeric local question label `{label}`.")
                continue
            question_labels.append(int(label))

        for match in QUESTION_ANCHOR_RE.finditer(line):
            anchor_numbers.append(int(match.group(1)))

    expected_count = len(expected_numbers)
    actual_question_count = len(question_labels)
    if actual_question_count != expected_count:
        warn(f"expected {expected_count} canonical question lines, found {actual_question_count} "
             "(file may be an incomplete draft).")
        return

    expected_local_numbers = list(range(1, expected_count + 1))
    if question_labels != expected_local_numbers:
        warn(f"local visible numbering must be exactly 1..{expected_count}, found {question_labels}.")
        return

    if len(anchor_numbers) != expected_count:
        warn(f"expected {expected_count} question anchors, found {len(anchor_numbers)}.")
        return

    if len(set(anchor_numbers)) != len(anchor_numbers):
        warn(f"question anchors must be unique, found duplicates in {anchor_numbers}.")
        return

    expected_anchor_numbers = list(expected_numbers)
    if anchor_numbers != expected_anchor_numbers:
        warn(f"expected global question anchors {expected_anchor_numbers}, found {anchor_numbers}.")


def replace_question_references_in_segment(segment: str, current_filepath: Path, question_targets: dict[int, Path]) -> str:
    """Replace plain-text QNN references in one non-code text segment with markdown links."""

    def repl(match: re.Match[str]) -> str:
        question_number = int(match.group(1))
        target_filepath = question_targets.get(question_number)
        if target_filepath is None:
            return match.group(0)

        anchor = f'q{question_number}'
        target = build_relative_markdown_link(current_filepath, target_filepath, anchor)
        return f'[Q{question_number}]({target})'

    return QUESTION_REFERENCE_RE.sub(repl, segment)


def link_dp420_question_references(text: str, filepath: Path, repo_root: Path) -> str:
    """Link plain-text QNN references to the actual split DP-420 practice-question anchors."""
    question_targets = build_dp420_question_target_map(repo_root)
    if not question_targets:
        return text

    lines = text.split('\n')
    result = []
    in_code_block = False

    for line in lines:
        if FENCE_RE.match(line):
            in_code_block = not in_code_block
            result.append(line)
            continue

        if in_code_block:
            result.append(line)
            continue

        parts = INLINE_CODE_SPAN_RE.split(line)
        updated_parts = []
        for index, part in enumerate(parts):
            if index % 2 == 1:
                updated_parts.append(part)
                continue
            updated_parts.append(replace_question_references_in_segment(part, filepath, question_targets))
        result.append(''.join(updated_parts))

    return '\n'.join(result)


def apply_learning_qa_fixes(original: str, filepath: Path, repo_root: Path) -> str:
    """Apply Q&A structural formatting for learning documents."""
    text = fix_broken_tables(original)
    preserve_existing_numbers = should_preserve_existing_question_numbers(text)
    if not preserve_existing_numbers:
        text = normalize_question_format(text)
    text = normalize_answer_labels(text)
    text = ensure_answer_labels(text)
    text = fix_csharp_indentation(text)
    text = ensure_qa_separators(text)
    text = normalize_reference_layout(text)
    if is_dp420_split_practice_file(filepath):
        text = renumber_dp420_split_questions_locally(text, filepath)
        text = ensure_dp420_question_anchors(text, filepath)
        validate_dp420_split_questions(text, filepath)
    if is_azure_cosmos_learning_file(repo_root, filepath):
        text = link_dp420_question_references(text, filepath, repo_root)
    if preserve_existing_numbers and not is_dp420_split_practice_file(filepath):
        return text
    if is_dp420_split_practice_file(filepath):
        return text
    return renumber_questions(text)


def process_file(filepath: Path, repo_root: Path) -> bool:
    """Apply custom formatting to a single file. Returns True if modified."""
    return rewrite_managed_markdown_file(filepath, repo_root=repo_root, transform_text=apply_basic_markdown_fixes)


def process_qa_file(filepath: Path, repo_root: Path) -> bool:
    """Apply Q&A structural formatting to a learning doc. Returns True if modified."""
    return rewrite_managed_markdown_file_with_context(filepath, repo_root=repo_root, transform_text=apply_learning_qa_fixes)


def fix_broken_tables(text: str) -> str:
    """Remove blank lines between consecutive table rows (fixes broken tables)."""
    lines = text.split('\n')
    result = []
    i = 0
    open_fence: tuple[str, int] | None = None

    while i < len(lines):
        line = lines[i]
        is_fence_line, open_fence = fence_state_after_line(line, open_fence)
        if is_fence_line:
            result.append(line)
            i += 1
        elif open_fence is None and TABLE_ROW_RE.match(line):
            table_lines, next_index = collect_table_block(lines, i)
            result.extend(table_lines)
            i = next_index
        else:
            result.append(line)
            i += 1

    return '\n'.join(result)


def normalize_question_format(text: str) -> str:
    """Convert various question formats to **N. Question text?**"""
    lines = text.split('\n')
    result = []
    open_fence: tuple[str, int] | None = None
    for line in lines:
        is_fence_line, open_fence = fence_state_after_line(line, open_fence)
        if is_fence_line:
            result.append(line)
            continue

        if open_fence is not None:
            result.append(line)
            continue

        split_inline = split_inline_question_answer(line)
        if split_inline is not None:
            result.extend(split_inline)
            continue

        normalized_question = normalize_question_only(line)
        if normalized_question is not None:
            result.append(normalized_question)
            continue

        result.append(line)

    return '\n'.join(result)


def _looks_like_qa_question(text: str) -> bool:
    """Heuristic: does this look like a Q&A question heading?"""
    question_starters = [
        'what ', 'how ', 'why ', 'when ', 'where ', 'which ',
        'explain ', 'describe ', 'compare ', 'implement ',
        'can you ', 'what\'s ', 'what is ', 'how do ',
    ]
    lower = text.lower()
    return any(lower.startswith(s) for s in question_starters) or '?' in text

def should_recover_from_code_block(line: str) -> bool:
    """Return True when a likely malformed fence should stop suppressing normal markdown processing."""
    stripped = line.strip()
    if not stripped:
        return False

    if HEADING_RE.match(line):
        return True

    if stripped.startswith((SHORT_ANSWER_MARKER, ANSWER_MARKER, '**Correct answer:')):
        return True

    return normalize_question_only(line) is not None


def parse_fence_declaration(line: str) -> tuple[str, tuple[str, int], str] | None:
    """Parse one Markdown fence line without relying on a backtracking-heavy regex."""
    stripped_line = line.lstrip(' ')
    indent = line[:len(line) - len(stripped_line)]
    if not stripped_line:
        return None

    marker_char = stripped_line[0]
    if marker_char not in {'`', '~'}:
        return None

    marker_len = len(stripped_line) - len(stripped_line.lstrip(marker_char))
    if marker_len < 3:
        return None

    remainder = stripped_line[marker_len:]
    if remainder and remainder[0].isspace():
        language = remainder.strip()
    else:
        language = remainder

    if language and not all(character.isalnum() or character in {'_', '#', '-', '+', '.'} for character in language):
        return None

    return indent, (marker_char, marker_len), language


def next_table_row_index(lines: list[str], start_index: int) -> int | None:
    """Return the next table-row index when blank lines are followed by another table row."""
    if start_index >= len(lines):
        return None
    if TABLE_ROW_RE.match(lines[start_index]):
        return start_index
    if lines[start_index].strip() != '':
        return None

    next_index = skip_blank_lines(lines, start_index)
    if next_index < len(lines) and TABLE_ROW_RE.match(lines[next_index]):
        return next_index
    return None


def collect_table_block(lines: list[str], start_index: int) -> tuple[list[str], int]:
    """Collect one Markdown table block while skipping blank lines only between table rows."""
    table_lines = []
    index = start_index
    while index < len(lines) and TABLE_ROW_RE.match(lines[index]):
        table_lines.append(lines[index])
        next_index = next_table_row_index(lines, index + 1)
        if next_index is None:
            return table_lines, index + 1
        index = next_index
    return table_lines, index


def flush_csharp_block(buffer: list[str], base_indent: str) -> list[str]:
    """Normalize one buffered C# fenced block while preserving one surrounding list indent."""
    if not buffer:
        return buffer

    stripped_buffer = []
    for line in buffer:
        if line.strip() == '':
            stripped_buffer.append('')
        elif line.startswith(base_indent):
            stripped_buffer.append(line[len(base_indent):])
        else:
            stripped_buffer.append(line)

    if _block_uses_standard_indent(stripped_buffer):
        return buffer

    reindented = _reindent_csharp_block(stripped_buffer)
    return [base_indent + line if line.strip() else line for line in reindented]


def parse_csharp_fence_start(line: str) -> tuple[str, tuple[str, int], bool] | None:
    """Return base indent, fence tuple, and whether the opened fence is a C# block."""
    fence_info = parse_fence_declaration(line)
    if fence_info is None:
        return None

    base_indent, open_fence, language = fence_info
    is_csharp_block = language.lower() in CSHARP_FENCE_LANGS if language else False
    return base_indent, open_fence, is_csharp_block


def is_matching_fence_close(line: str, open_fence: tuple[str, int] | None) -> bool:
    """Return True when one line closes the currently open fence."""
    fence_info = parse_fence_declaration(line)
    if fence_info is None or fence_info[2] or open_fence is None:
        return False

    marker_char, marker_len = fence_info[1]
    return marker_char == open_fence[0] and marker_len >= open_fence[1]


def is_question_label(label: str) -> bool:
    """Return True when a question label is numeric or a prefixed Q/AQ/PQ-style label."""
    return bool(QUESTION_LABEL_RE.match(label.strip()))


def split_question_anchor_suffix(line: str) -> tuple[str, str | None]:
    """Return one line without a trailing DP-420 question anchor and the anchor number if present."""
    stripped = line.rstrip()
    anchor_start = stripped.rfind(QUESTION_ANCHOR_PREFIX)
    if anchor_start == -1:
        return stripped, None

    prefix = stripped[:anchor_start].rstrip()
    anchor = stripped[anchor_start:]
    if not anchor.startswith(QUESTION_ANCHOR_PREFIX) or not anchor.endswith(QUESTION_ANCHOR_SUFFIX):
        return stripped, None

    question_number = anchor[len(QUESTION_ANCHOR_PREFIX):-len(QUESTION_ANCHOR_SUFFIX)]
    if not question_number.isdigit() or len(question_number) > 3:
        return stripped, None

    return prefix, question_number


def parse_full_question_line(line: str) -> tuple[str, str] | None:
    """Parse fully bold question lines such as **Q38. What is ...?**."""
    stripped, _ = split_question_anchor_suffix(line.strip())
    match = QUESTION_CAPTURE_RE.match(stripped)
    if not match:
        return None

    content = match.group(1).strip()
    label, separator, question_text = content.partition('. ')
    if not separator or not is_question_label(label):
        return None

    return label.strip(), question_text.strip()


def parse_prefixed_question_line(line: str) -> tuple[str, str] | None:
    """Parse prefixed question lines such as **PQ1 (Scenario).** Which option...?"""
    stripped, _ = split_question_anchor_suffix(line.strip())
    if not stripped.startswith('**'):
        return None

    closing_index = stripped.find('**', 2)
    if closing_index == -1 or closing_index == len(stripped) - 2:
        return None

    label_part = stripped[2:closing_index].strip()
    if not label_part.endswith('.'):
        return None

    label = label_part[:-1].strip()
    if not is_question_label(label):
        return None

    question_text = stripped[closing_index + 2:].strip()
    if not question_text:
        return None

    return label, question_text


def normalize_question_only(line: str) -> str | None:
    """Normalize a single question line into the canonical numeric bold form."""
    stripped = line.strip()
    if stripped.startswith('**Question:') and stripped.endswith('**'):
        question_text = stripped[len('**Question:'):-2].strip()
        if question_text.rstrip('*').rstrip().endswith('?'):
            return f'**0. {question_text}**'

    match = H3_BOLD_RE.match(line)
    if match:
        question_text = match.group(2).strip()
        if question_text.endswith('?') or _looks_like_qa_question(question_text):
            return f'**0. {question_text}**'

    match = ORDERED_LIST_BOLD_RE.match(line)
    if match:
        question_text = match.group(2).strip()
        if '?' in question_text or _looks_like_qa_question(question_text):
            return f'**0. {question_text}**'

    parsed_prefixed = parse_prefixed_question_line(line)
    if parsed_prefixed is not None:
        _, question_text = parsed_prefixed
        return f'**0. {question_text}**'

    parsed_full = parse_full_question_line(line)
    if parsed_full is not None:
        _, question_text = parsed_full
        return f'**0. {question_text}**'

    return None


def split_inline_question_answer(line: str) -> list[str] | None:
    """Split inline question + answer-marker lines into canonical multi-line question blocks."""
    stripped = line.strip()
    for marker in (SHORT_ANSWER_MARKER, ANSWER_MARKER):
        marker_index = stripped.find(f' {marker}')
        if marker_index <= 0:
            continue

        question_part = stripped[:marker_index].strip()
        answer_text = stripped[marker_index + 1 + len(marker):].strip()
        normalized_question = normalize_question_only(question_part)
        if normalized_question is None:
            continue

        result = [normalized_question, '', ANSWER_MARKER]
        if answer_text:
            result.extend(['', answer_text])
        else:
            result.append('')
        return result

    return None


def normalize_answer_labels(text: str) -> str:
    """Normalize short-answer labels to the canonical **Answer:** marker."""
    lines = text.split('\n')
    result = []
    in_code_block = False

    for line in lines:
        if FENCE_RE.match(line):
            in_code_block = not in_code_block
            result.append(line)
            continue

        if in_code_block and should_recover_from_code_block(line):
            in_code_block = False

        if in_code_block:
            result.append(line)
            continue

        stripped = line.strip()
        if stripped.startswith(SHORT_ANSWER_MARKER):
            suffix = stripped[len(SHORT_ANSWER_MARKER):].strip()
            result.append(f'{ANSWER_MARKER} {suffix}'.rstrip())
            continue

        result.append(line)

    return '\n'.join(result)


def strip_general_course_link(line: str) -> str:
    """Remove the generic DP-420 course link from one official Microsoft Learn line."""
    return line.replace(GENERAL_DP420_COURSE_LINK, '')


def collapse_blank_lines_outside_code(lines: list[str]) -> list[str]:
    """Collapse repeated blank lines outside fenced code blocks."""
    result = []
    in_code_block = False
    previous_blank = False

    for line in lines:
        if FENCE_RE.match(line):
            in_code_block = not in_code_block
            result.append(line)
            previous_blank = False
            continue

        if in_code_block:
            result.append(line)
            previous_blank = False
            continue

        if line.strip() == '':
            if previous_blank:
                continue
            result.append('')
            previous_blank = True
            continue

        result.append(line)
        previous_blank = False

    return result


def extract_question_reference_lines(block_lines: list[str]) -> tuple[list[str], str | None, str | None]:
    """Return cleaned block lines plus any extracted related/offical reference lines."""
    related_line = None
    official_line = None
    cleaned_lines = []
    in_code_block = False

    for line in block_lines:
        if FENCE_RE.match(line):
            in_code_block = not in_code_block
            cleaned_lines.append(line)
            continue

        if not in_code_block and line.startswith(RELATED_LEARNING_PREFIX):
            related_line = line.strip()
            continue

        if not in_code_block and line.startswith(OFFICIAL_MICROSOFT_LEARN_PREFIX):
            official_line = strip_general_course_link(line.strip())
            continue

        cleaned_lines.append(line)

    return collapse_blank_lines_outside_code(cleaned_lines), related_line, official_line


def split_trailing_separator(lines: list[str]) -> tuple[list[str], bool]:
    """Return block body without trailing separator and whether one was present."""
    cleaned_lines = lines[:]
    has_separator = False

    while cleaned_lines and cleaned_lines[-1].strip() == '':
        cleaned_lines.pop()

    if cleaned_lines and SEPARATOR_RE.match(cleaned_lines[-1]):
        has_separator = True
        cleaned_lines.pop()
        while cleaned_lines and cleaned_lines[-1].strip() == '':
            cleaned_lines.pop()

    return cleaned_lines, has_separator


def append_question_references(result: list[str], related_line: str | None, official_line: str | None) -> None:
    """Append normalized question references to one block body."""
    if not related_line and not official_line:
        return

    if result and result[-1].strip() != '':
        result.append('')
    if related_line:
        result.append(related_line)
    if related_line and official_line:
        result.append('')
    if official_line:
        result.append(official_line)


def append_trailing_separator(result: list[str], has_separator: bool) -> None:
    """Append one normalized separator block when the original block ended with a separator."""
    if not has_separator:
        return

    if result and result[-1].strip() != '':
        result.append('')
    result.append('---')
    result.append('')


def normalize_question_reference_block(block_lines: list[str]) -> list[str]:
    """Move Q&A reference lines to the bottom of one question block."""
    cleaned_lines, related_line, official_line = extract_question_reference_lines(block_lines)
    result, has_separator = split_trailing_separator(cleaned_lines)

    append_question_references(result, related_line, official_line)
    append_trailing_separator(result, has_separator)

    return result


def normalize_reference_layout(text: str) -> str:
    """Ensure question blocks follow Question → Answer → Explanation/Examples → References."""
    lines = text.split('\n')
    result = []
    i = 0

    while i < len(lines):
        line = lines[i]
        if not is_question_line(line):
            result.append(line)
            i += 1
            continue

        block_lines = [line]
        i += 1
        in_code_block = False

        while i < len(lines):
            current = lines[i]
            if FENCE_RE.match(current):
                in_code_block = not in_code_block

            if not in_code_block and (is_question_line(current) or SECTION_HEADING_RE.match(current)):
                break

            block_lines.append(current)
            i += 1

        result.extend(normalize_question_reference_block(block_lines))

    return '\n'.join(result)


def is_question_line(line: str) -> bool:
    """Return True when the line is a canonical fully bold question line."""
    return parse_full_question_line(line) is not None


def is_answer_marker_line(line: str) -> bool:
    """Return True when the line begins an answer marker for a question block."""
    stripped = line.strip()
    return stripped.startswith((ANSWER_MARKER, '**Correct answer:'))


def is_choice_line(line: str) -> bool:
    """Return True when the line is an A/B/C-style multiple-choice option."""
    return bool(CHOICE_LINE_RE.match(line))


def next_meaningful_line_status(lines: list[str], start_index: int) -> tuple[str, int]:
    """Classify the first meaningful content that follows a question line."""
    saw_choice_prompt = False
    index = start_index

    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        if not stripped:
            index += 1
            continue

        if is_answer_marker_line(line):
            return 'has-answer', index

        if is_question_line(line) or HEADING_RE.match(line) or SEPARATOR_RE.match(line):
            return 'boundary', index

        if is_choice_line(line):
            saw_choice_prompt = True
            index += 1
            continue

        if saw_choice_prompt:
            return 'prompt-content', index

        return 'needs-answer', index

    return 'eof', len(lines)


def ensure_answer_labels(text: str) -> str:
    """Ensure **Answer:** appears after every question block."""
    lines = text.split('\n')
    result = []
    in_code_block = False

    i = 0
    while i < len(lines):
        line = lines[i]
        if FENCE_RE.match(line):
            in_code_block = not in_code_block

        if in_code_block and should_recover_from_code_block(line):
            in_code_block = False

        if not in_code_block and is_question_line(line):
            result.append(line)
            status, next_index = next_meaningful_line_status(lines, i + 1)
            if status == 'needs-answer':
                result.append('')
                result.append('**Answer:**')
                result.append('')
                i = next_index
                continue

            i += 1
            continue

        result.append(line)
        i += 1


    return '\n'.join(result)


def fix_csharp_indentation(text: str) -> str:
    """Fix non-standard indentation in C# code blocks to 4-space."""
    lines = text.split('\n')
    result = []
    in_code_block = False
    is_csharp_block = False
    open_fence = None
    fence_base_indent = ''
    csharp_buffer = []

    for line in lines:
        if not in_code_block:
            fence_state = parse_csharp_fence_start(line)
            if fence_state is not None:
                fence_base_indent, open_fence, is_csharp_block = fence_state
                in_code_block = True
                csharp_buffer = []
                result.append(line)
                continue

            result.append(line)
            continue

        if is_matching_fence_close(line, open_fence):
            if is_csharp_block:
                result.extend(flush_csharp_block(csharp_buffer, fence_base_indent))
                csharp_buffer = []
            in_code_block = False
            is_csharp_block = False
            open_fence = None
            fence_base_indent = ''
            result.append(line)
            continue

        if is_csharp_block:
            csharp_buffer.append(line)
        else:
            result.append(line)

    # Handle unclosed fence (shouldn't happen with valid markdown)
    if csharp_buffer:
        result.extend(flush_csharp_block(csharp_buffer, fence_base_indent))

    return '\n'.join(result)


def _block_uses_standard_indent(lines: list[str]) -> bool:
    """Check if a code block already uses 4-space indentation."""
    for line in lines:
        if not line.strip():
            continue
        leading = len(line) - len(line.lstrip(' '))
        if leading > 0 and leading % 4 != 0:
            return False
    return True


def _csharp_code_part(line: str, in_block_comment: bool) -> tuple[str, bool]:
    """Return the code-only part of a C# line (strings/chars/comments stripped).

    Braces inside string literals, char literals, and comments must not affect
    indentation depth. Block-comment state carries across lines.
    """
    code: list[str] = []
    index = 0
    while index < len(line):
        if in_block_comment:
            end = line.find('*/', index)
            if end == -1:
                return ''.join(code), True
            in_block_comment = False
            index = end + 2
            continue
        ch = line[index]
        nxt = line[index + 1] if index + 1 < len(line) else ''
        if ch == '/' and nxt == '/':
            break
        if ch == '/' and nxt == '*':
            in_block_comment = True
            index += 2
            continue
        if ch in ('"', "'"):
            quote = ch
            verbatim = quote == '"' and index > 0 and line[index - 1] == '@'
            index += 1
            while index < len(line):
                if verbatim and line[index] == '"' and index + 1 < len(line) and line[index + 1] == '"':
                    index += 2
                    continue
                if line[index] == quote and not verbatim:
                    index += 1
                    break
                if verbatim and line[index] == quote:
                    index += 1
                    break
                if not verbatim and line[index] == '\\':
                    index += 1
                index += 1
            code.append('""' if quote == '"' else "''")
            continue
        code.append(ch)
        index += 1
    return ''.join(code), in_block_comment


def _reindent_csharp_block(lines: list[str]) -> list[str]:
    """Re-indent a C# code block based on brace nesting depth in code only."""
    result = []
    depth = 0
    in_block_comment = False
    for line in lines:
        stripped = line.strip()
        if not stripped:
            result.append('')
            continue

        code_part, in_block_comment = _csharp_code_part(line, in_block_comment)
        code_stripped = code_part.strip()

        # A leading closing brace dedents this line only; it is restored for
        # following lines when the same line reopens a block (`} else {`).
        leading_close = 1 if code_stripped.startswith(('}', ');')) else 0
        effective_depth = max(0, depth - leading_close)

        result.append('    ' * effective_depth + stripped)

        net_braces = code_part.count('{') - code_part.count('}')
        depth = max(0, effective_depth + net_braces + leading_close)

    return result


def _fix_indent_line(line: str) -> str:
    """Convert 1-space or 3-space indentation to 4-space for a single line."""
    if not line or line[0] != ' ':
        return line

    # Count leading spaces
    stripped = line.lstrip(' ')
    leading = len(line) - len(stripped)

    if leading == 0:
        return line

    if leading % 4 == 0:
        return line  # Already 4-space aligned

    if leading % 3 == 0:
        indent_level = leading // 3
        return '    ' * indent_level + stripped

    if leading < 4:
        return '    ' * leading + stripped

    return line


def previous_non_empty_line(lines: list[str]) -> str | None:
    """Return the last non-empty line from one buffer."""
    for line in reversed(lines):
        if line.strip():
            return line
    return None


def should_insert_separator_before_question(result: list[str]) -> bool:
    """Return True when the preceding content needs one Q&A separator."""
    previous_line = previous_non_empty_line(result)
    if previous_line is None:
        return False
    return not SEPARATOR_RE.match(previous_line) and not HEADING_RE.match(previous_line)


def append_separator_before_question(result: list[str]) -> None:
    """Append one separator block before the next question when needed."""
    if not should_insert_separator_before_question(result):
        return

    if result and result[-1].strip() != '':
        result.append('')
    result.extend(['---', ''])


def ensure_qa_separators(text: str) -> str:
    """Ensure --- separator exists between Q&A blocks."""
    lines = text.split('\n')
    result = []
    in_code_block = False

    for line in lines:
        if FENCE_RE.match(line):
            in_code_block = not in_code_block

        if in_code_block and should_recover_from_code_block(line):
            in_code_block = False

        if not in_code_block and is_question_line(line):
            append_separator_before_question(result)

        result.append(line)

    return '\n'.join(result)


def should_preserve_existing_question_numbers(text: str) -> bool:
    """Return True when a document explicitly says global question numbering must remain unchanged."""
    return GLOBAL_NUMBERING_NOTE in text


def renumber_questions(text: str) -> str:
    """Re-number questions sequentially across the whole file."""
    lines = text.split('\n')
    result = []
    in_code_block = False
    counter = 0

    for line in lines:
        if FENCE_RE.match(line):
            in_code_block = not in_code_block

        if in_code_block and should_recover_from_code_block(line):
            in_code_block = False

        if not in_code_block:
            parsed_question = parse_full_question_line(line)
            if parsed_question is not None:
                _, question_text = parsed_question
                counter += 1
                result.append(f'**{counter}. {question_text}**')
                continue

        result.append(line)

    return '\n'.join(result)


def validate_repo_scoped_path(path: Path, repo_root: Path) -> Path:
    """Resolve one CLI target path and ensure it stays inside the trusted repository root."""
    resolved_path = path.resolve()
    trusted_repo_root = repo_root.resolve()

    if not has_repo_root_markers(trusted_repo_root):
        raise ValueError(f"CLI paths must stay inside a repository checkout: {trusted_repo_root}")

    try:
        resolved_path.relative_to(trusted_repo_root)
    except ValueError as error:
        raise ValueError(f"CLI paths must stay inside the repository root: {resolved_path}") from error

    return resolved_path


def resolve_path_argument(argument: str, base_path: Path, repo_root: Path) -> Path:
    """Resolve a CLI path argument relative to the supplied base path."""
    path_argument = Path(argument)
    if path_argument.is_absolute():
        resolved_path = path_argument.resolve()
    else:
        resolved_path = (base_path / path_argument).resolve()

    if resolved_path.suffix.lower() == '.md':
        return validate_managed_markdown_path(resolved_path, repo_root=repo_root)

    return validate_repo_scoped_path(resolved_path, repo_root)


def discover_markdown_files(root_path: Path) -> list[Path]:
    """Return every Markdown file beneath the provided path."""
    return list(_discover_markdown_files(root_path.resolve()))


def resolve_cli_scope(start: Path, arguments: list[str]) -> tuple[Path, list[Path]]:
    """Resolve the repository root and Markdown files targeted by the CLI arguments."""
    repo_root = find_repo_root(start)
    if not arguments:
        return repo_root, discover_markdown_files(repo_root)

    resolved_paths = [resolve_path_argument(argument, start, repo_root) for argument in arguments]
    markdown_files: list[Path] = []
    seen_paths: set[Path] = set()

    for resolved_path in resolved_paths:
        candidates = discover_markdown_files(resolved_path) if resolved_path.is_dir() else [resolved_path]
        for candidate in candidates:
            if candidate.suffix.lower() != '.md' or not candidate.is_file():
                continue
            if candidate in seen_paths:
                continue

            seen_paths.add(candidate)
            markdown_files.append(candidate)

    return repo_root, sorted(markdown_files)


def is_learning_markdown_file(repo_root: Path, filepath: Path) -> bool:
    """Return True when the file lives under the learning/ subtree."""
    learning_dir = (repo_root / 'learning').resolve()
    try:
        filepath.resolve().relative_to(learning_dir)
        return True
    except ValueError:
        return False


def iter_learning_markdown_files(repo_root: Path, markdown_files: list[Path] | None = None) -> list[Path]:
    """Return selected Markdown files that live under learning/."""
    candidates = markdown_files if markdown_files is not None else discover_markdown_files(repo_root / 'learning')
    return sorted(filepath for filepath in candidates if is_learning_markdown_file(repo_root, filepath))


def iter_learning_qa_files(repo_root: Path, markdown_files: list[Path] | None = None) -> list[Path]:
    """Return learning docs that should receive Q&A structural normalization."""
    learning_dir = (repo_root / 'learning').resolve()
    selected_files = []
    for filepath in iter_learning_markdown_files(repo_root, markdown_files):
        relative_path = filepath.resolve().relative_to(learning_dir)
        if relative_path.name in EXCLUDED_FROM_QA:
            continue
        if relative_path.parts and relative_path.parts[0] in EXCLUDED_QA_PATH_PREFIXES:
            continue
        selected_files.append(filepath)
    return sorted(selected_files)


def get_learning_relative_path(repo_root: Path, filepath: Path) -> Path:
    """Return one learning-file path relative to `learning/`."""
    learning_dir = (repo_root / 'learning').resolve()
    return filepath.resolve().relative_to(learning_dir)


def is_learning_root_readme(repo_root: Path, filepath: Path) -> bool:
    """Return True when one file is the root `learning/README.md`."""
    return get_learning_relative_path(repo_root, filepath) == Path(README_FILENAME)


def is_learning_path_readme(repo_root: Path, filepath: Path) -> bool:
    """Return True when one file is a grouped-path README under `learning/<path>/README.md`."""
    relative_path = get_learning_relative_path(repo_root, filepath)
    return len(relative_path.parts) == 2 and relative_path.name == README_FILENAME


def is_learning_module_file(repo_root: Path, filepath: Path) -> bool:
    """Return True when one file is a grouped-path module markdown file."""
    relative_path = get_learning_relative_path(repo_root, filepath)
    return len(relative_path.parts) == 2 and relative_path.name != README_FILENAME


def first_non_empty_line_index(lines: list[str]) -> int | None:
    """Return the first non-empty line index in one list of lines."""
    for index, line in enumerate(lines):
        if line.strip():
            return index
    return None


def build_learning_title_from_filename(filename: str) -> str:
    """Humanize one learning-module filename slug into a reasonable fallback H1."""
    match = LEARNING_MODULE_FILENAME_RE.match(filename)
    if not match:
        return filename.rsplit('.', 1)[0]

    title_tokens = []
    for index, token in enumerate(match.group('slug').split('-')):
        normalized_token = token.lower()
        if normalized_token in LEARNING_CONNECTOR_TOKENS and index > 0:
            title_tokens.append(normalized_token)
            continue

        title_tokens.append(LEARNING_TITLE_TOKENS.get(normalized_token, token.capitalize()))

    return ' '.join(title_tokens)


def normalize_learning_readme_headings(text: str) -> str:
    """Normalize path README section-heading aliases to the canonical naming."""
    lines = text.split('\n')
    updated_lines = []
    for line in lines:
        stripped = line.strip()
        updated_lines.append(LEARNING_MODULES_HEADING_ALIASES.get(stripped, line))
    return '\n'.join(updated_lines)


def ensure_learning_module_h1(text: str, filepath: Path) -> str:
    """Insert one filename-derived H1 when a learning module is missing it."""
    lines = text.split('\n')
    first_index = first_non_empty_line_index(lines)
    if first_index is None:
        return text

    first_line = lines[first_index].strip()
    if first_line.startswith('# '):
        return text

    title = build_learning_title_from_filename(filepath.name)
    prefix_lines = lines[:first_index]
    suffix_lines = lines[first_index:]
    inserted_lines = [*prefix_lines, f'# {title}', '', *suffix_lines]
    return '\n'.join(inserted_lines)


def apply_learning_structure_fixes(original: str, filepath: Path, repo_root: Path) -> str:
    """Apply safe, repository-wide structure fixes for learning markdown files."""
    text = original
    if is_learning_path_readme(repo_root, filepath):
        text = normalize_learning_readme_headings(text)
    elif is_learning_module_file(repo_root, filepath):
        text = ensure_learning_module_h1(text, filepath)
    return text


def process_learning_structure_file(filepath: Path, repo_root: Path) -> bool:
    """Apply strict learning structure fixes to one trusted learning markdown file."""
    return rewrite_managed_markdown_file_with_context(
        filepath,
        repo_root=repo_root,
        transform_text=apply_learning_structure_fixes,
    )


def collect_learning_readme_module_links(lines: list[str]) -> list[str]:
    """Return the module filenames linked from one path README's Modules section."""
    linked_modules: list[str] = []
    in_modules_section = False

    for line in lines:
        if line.startswith('## '):
            in_modules_section = line.strip() == LEARNING_MODULES_HEADING
            continue

        if not in_modules_section:
            continue

        linked_modules.extend(LEARNING_LINK_RE.findall(line))

    return linked_modules


def expected_learning_module_filenames(folder_path: Path) -> list[str]:
    """Return the sorted module filenames that one path README should list."""
    return sorted(
        candidate.name
        for candidate in folder_path.iterdir()
        if candidate.is_file() and candidate.name != README_FILENAME and LEARNING_MODULE_FILENAME_RE.match(candidate.name)
    )


def validate_learning_root_readme(relative_path: Path, first_line: str) -> list[str]:
    """Return violations for the root `learning/README.md`."""
    if first_line.startswith('# '):
        return []
    return [f'{relative_path}: root learning README must start with an H1 heading.']


def validate_learning_path_location(relative_path: Path) -> list[str]:
    """Return location and folder-name violations for one learning Markdown file."""
    if len(relative_path.parts) != 2:
        return [f'{relative_path}: learning markdown files must live directly under one path folder (learning/<path>/<file>.md).']

    folder_name = relative_path.parts[0]
    if LEARNING_PATH_NAME_RE.match(folder_name):
        return []

    return [f'{relative_path}: path folder names must use lowercase kebab-case.']


def validate_learning_path_readme(filepath: Path, relative_path: Path, lines: list[str], first_line: str) -> list[str]:
    """Return strict structure violations for one grouped-path README."""
    violations: list[str] = []
    headings = {line.strip() for line in lines if line.startswith('## ')}

    if not first_line.startswith('# '):
        violations.append(f'{relative_path}: path README files must start with an H1 heading.')
    if LEARNING_MODULES_HEADING not in headings:
        violations.append(f'{relative_path}: path README files must include a `{LEARNING_MODULES_HEADING}` section.')
    if LEARNING_NOTES_HEADING not in headings:
        violations.append(f'{relative_path}: path README files must include a `{LEARNING_NOTES_HEADING}` section.')

    linked_modules = collect_learning_readme_module_links(lines)
    expected_modules = expected_learning_module_filenames(filepath.parent)
    if linked_modules != expected_modules:
        violations.append(
            f'{relative_path}: `{LEARNING_MODULES_HEADING}` links must list every module file exactly once in filename order. '
            f'Expected {expected_modules}, found {linked_modules}.',
        )

    return violations


def validate_learning_module(relative_path: Path, first_line: str) -> list[str]:
    """Return strict naming and structure violations for one learning module file."""
    violations: list[str] = []
    filename = relative_path.name

    if not LEARNING_MODULE_FILENAME_RE.match(filename):
        violations.append(f'{relative_path}: module filenames must match `NN-slug.md` or `NNx-slug.md` in lowercase kebab-case.')
    if not first_line.startswith('# '):
        violations.append(f'{relative_path}: module files must start with an H1 heading.')

    return violations


def validate_learning_markdown_file(repo_root: Path, filepath: Path) -> list[str]:
    """Return strict learning-structure violations for one Markdown file."""
    relative_path = get_learning_relative_path(repo_root, filepath)
    lines = filepath.read_text(encoding='utf-8').splitlines()
    first_index = first_non_empty_line_index(lines)
    first_line = lines[first_index].strip() if first_index is not None else ''

    if is_learning_root_readme(repo_root, filepath):
        return validate_learning_root_readme(relative_path, first_line)

    location_violations = validate_learning_path_location(relative_path)
    if len(relative_path.parts) != 2:
        return location_violations

    if is_learning_path_readme(repo_root, filepath):
        return [
            *location_violations,
            *validate_learning_path_readme(filepath, relative_path, lines, first_line),
        ]

    return [
        *location_violations,
        *validate_learning_module(relative_path, first_line),
    ]


def validate_learning_markdown_structure(repo_root: Path, markdown_files: list[Path] | None = None) -> list[str]:
    """Return repository-wide learning structure and naming violations."""
    return [
        violation
        for filepath in iter_learning_markdown_files(repo_root, markdown_files)
        for violation in validate_learning_markdown_file(repo_root, filepath)
    ]


def find_repo_root(start: Path) -> Path:
    """Walk up from start until a .git or .markdownlint.json is found."""
    for directory in [start.resolve(), *start.resolve().parents]:
        if (directory / '.git').exists() or (directory / '.markdownlint.json').exists():
            return directory
    return start.resolve()


def markdownlint_available() -> bool:
    return shutil.which('markdownlint') is not None


def probe_markdownlint_command(repo_root: Path, command: list[str]) -> tuple[bool, str]:
    """Return whether the markdownlint command starts successfully."""
    result = subprocess.run([*command, '--version'], cwd=repo_root, capture_output=True, text=True)
    return result.returncode == 0, (result.stdout + result.stderr).strip()


def is_known_node18_markdownlint_runtime_crash(command_output: str) -> bool:
    """Return True when output matches the Node 18 regex-flag crash from newer markdownlint installs."""
    return 'string-width/index.js' in command_output and 'Invalid regular expression flags' in command_output


def resolve_markdownlint_command(repo_root: Path) -> list[str] | None:
    """Return a working markdownlint command, falling back to npm exec when needed."""
    global_probe_output = ''

    if markdownlint_available():
        global_command = ['markdownlint']
        global_ok, global_output = probe_markdownlint_command(repo_root, global_command)
        if global_ok:
            return global_command
        global_probe_output = global_output

    if shutil.which('npm') is None:
        if global_probe_output:
            print(global_probe_output)
        return None

    fallback_command = [
        'npm',
        'exec',
        '--yes',
        f'--package={MARKDOWNLINT_FALLBACK_PACKAGE}',
        '--',
        'markdownlint',
    ]
    fallback_ok, fallback_output = probe_markdownlint_command(repo_root, fallback_command)
    if fallback_ok:
        if global_probe_output:
            print(f"Using npm exec {MARKDOWNLINT_FALLBACK_PACKAGE} for markdownlint commands.")
        return fallback_command

    if global_probe_output:
        print(global_probe_output)
    if fallback_output:
        print(fallback_output)

    return None


def run_markdownlint(repo_root: Path, markdown_files: list[Path], fix: bool, markdownlint_command: list[str]) -> int:
    cmd = markdownlint_command.copy()
    if fix:
        cmd.append('--fix')
    if not markdown_files:
        return 0
    cmd.extend(str(path) for path in markdown_files)
    result = subprocess.run(cmd, cwd=repo_root, capture_output=True, text=True)
    output = (result.stdout + result.stderr).strip()
    if output:
        print(output)
    return result.returncode


def report_step_result(updated_count: int) -> None:
    """Print the standard summary for one formatting step."""
    if updated_count:
        print(f"  {updated_count} file(s) updated.\n")
    else:
        print(NO_CHANGES_NEEDED_MESSAGE)


def run_processing_step(
    repo_root: Path,
    filepaths: list[Path],
    processor,
    step_message: str,
    changed_label: str,
) -> int:
    """Run one formatter step across a set of files and print per-file updates."""
    print(step_message)
    updated_count = 0
    for filepath in filepaths:
        if processor(filepath):
            print(f"  {changed_label}: {filepath.relative_to(repo_root)}")
            updated_count += 1
    report_step_result(updated_count)
    return updated_count


def run_learning_processing_steps(repo_root: Path, markdown_files: list[Path]) -> None:
    """Run the learning-doc-only formatter steps when the learning directory exists."""
    learning_dir = repo_root / 'learning'
    if not learning_dir.is_dir():
        return

    learning_markdown_files = iter_learning_markdown_files(repo_root, markdown_files)
    run_processing_step(
        repo_root,
        learning_markdown_files,
        partial(process_learning_structure_file, repo_root=repo_root),
        'Step 2: Enforcing learning file structure and naming conventions...',
        'Structured',
    )

    learning_qa_files = iter_learning_qa_files(repo_root, markdown_files)
    run_processing_step(
        repo_root,
        learning_qa_files,
        partial(process_qa_file, repo_root=repo_root),
        'Step 3: Standardizing Q&A structure in learning docs...',
        'Formatted',
    )

    run_processing_step(
        repo_root,
        learning_markdown_files,
        partial(process_file, repo_root=repo_root),
        'Step 4: Re-aligning tables after structural changes...',
        'Re-aligned',
    )


def run_markdownlint_pipeline(repo_root: Path, markdown_files: list[Path]) -> int:
    """Run markdownlint fix and report passes, including fallback resolution.

    Returns the Step 6 (check-only) exit code so lint failures fail the run
    instead of being swallowed; a missing markdownlint is an error (exit 1),
    matching the generic shared formatter.
    """
    markdownlint_command = resolve_markdownlint_command(repo_root)
    if markdownlint_command is None:
        print(f"Error: no usable markdownlint command is available. Install a working markdownlint or ensure npm can run {MARKDOWNLINT_FALLBACK_PACKAGE}.")
        return 1

    print('Step 5: Running markdownlint --fix...')
    run_markdownlint(repo_root, markdown_files, fix=True, markdownlint_command=markdownlint_command)
    print('  Done.\n')

    print('Step 6: Checking for remaining issues...')
    rc = run_markdownlint(repo_root, markdown_files, fix=False, markdownlint_command=markdownlint_command)
    if rc == 0:
        print('  All clean!')
    else:
        print('\n  The issues above require manual fixes.')
    return rc


def run_learning_structure_validation(repo_root: Path, markdown_files: list[Path]) -> None:
    """Validate strict learning-doc structure and fail the run when violations remain."""
    learning_dir = repo_root / 'learning'
    if not learning_dir.is_dir():
        return

    print('Step 7: Validating learning file structure and naming conventions...')
    violations = validate_learning_markdown_structure(repo_root, markdown_files)
    if not violations:
        print('  All learning markdown files match the strict structure and naming rules!')
        return

    for violation in violations:
        print(f'  {violation}')
    raise SystemExit(1)


def main() -> int:
    repo_root, markdown_files = resolve_cli_scope(Path.cwd(), sys.argv[1:])
    print(f"Repository root: {repo_root}\n")

    run_processing_step(
        repo_root,
        markdown_files,
        partial(process_file, repo_root=repo_root),
        'Step 1: Applying custom fixes (whitespace-only lines, table alignment)...',
        'Fixed',
    )
    run_learning_processing_steps(repo_root, markdown_files)
    lint_return_code = run_markdownlint_pipeline(repo_root, markdown_files)
    if lint_return_code != 0:
        return lint_return_code
    run_learning_structure_validation(repo_root, markdown_files)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
