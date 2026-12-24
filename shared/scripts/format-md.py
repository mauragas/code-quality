#!/usr/bin/env python3
"""
Markdown formatting automation script.

Applies formatting rules that markdownlint --fix cannot handle:
  - Replaces whitespace-only lines with truly empty lines
  - Aligns markdown table column separators vertically
    - Normalizes Mermaid flowchart and sequence diagram label line breaks
    - Replaces boxed branch markers inside Mermaid labels with compact bullets

The script no longer reformats boxed ASCII diagrams inside ```text fences.
Instead, it reports those blocks and explains that they should be transformed
into Mermaid diagrams.

Then runs markdownlint --fix for all other auto-fixable rules,
and reports any remaining issues that require manual attention.

Usage:
    python3 format-md.py            # auto-detects repo root
    python3 format-md.py /path/to/repo
    python3 format-md.py /path/to/repo docs/guide.md docs/api.md
    python3 format-md.py docs/guide.md docs/api.md

Repository-relative Markdown paths that must be excluded can be listed in an
optional ``.code-quality.json`` file at the repository root:

    {"formatMdExcludePaths": ["generated/AnalyzerReleases.Shipped.md"]}

Without that file (or without that key), no file paths are excluded.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path


TABLE_SEPARATOR_PATTERN = re.compile(r'^[\s\-:]+$')
TABLE_ROW_PATTERN = re.compile(r'^\s*\|')
FENCE_PATTERN = re.compile(r'^\s*(`{3,}|~{3,})')
ATX_HEADING_PATTERN = re.compile(r'^\s{0,3}#{1,6}(?:\s+|$)')
SETEXT_HEADING_UNDERLINE_PATTERN = re.compile(r'^\s{0,3}(?:=+|-+)\s*$')
LIST_MARKER_PATTERN = re.compile(r'^\s{0,3}(?:[-+*]|\d+[.)])\s+')
BLOCKQUOTE_PATTERN = re.compile(r'^\s{0,3}>')
REFERENCE_DEFINITION_PATTERN = re.compile(r'^\s{0,3}\[[^\]]+\]:')
INDENTED_CODE_BLOCK_PATTERN = re.compile(r'^(?: {4,}|\t)')
HTML_BLOCK_PATTERN = re.compile(r'^\s*<[^>]+>')
MERMAID_BRANCH_MARKER_PATTERN = re.compile(r'(<br\s*/?>)\s*[├└][─-]{1,2}\s*')
SUPPORTED_MERMAID_DIAGRAM_TYPES = {'flowchart', 'graph', 'sequencediagram'}
CLASS_DIAGRAM_TYPE = 'classdiagram'

ASCII_BOX_TOP_LEFT_CHARACTERS = {'┌', '╭', '+'}
ASCII_BOX_TOP_RIGHT_CHARACTERS = {'┐', '╮', '+'}
ASCII_BOX_BOTTOM_LEFT_CHARACTERS = {'└', '╰', '+'}
ASCII_BOX_BOTTOM_RIGHT_CHARACTERS = {'┘', '╯', '+'}
ASCII_BOX_CONTENT_LEFT_CHARACTERS = {'│', '║', '|', '├', '┝', '┞', '┟', '┠', '┡', '┢', '┣', '╞', '╟', '╠', '+'}
ASCII_BOX_CONTENT_RIGHT_CHARACTERS = {'│', '║', '|', '┤', '┥', '┦', '┧', '┨', '┩', '┪', '┫', '╡', '╢', '╣', '+'}
ASCII_BOX_HORIZONTAL_CHARACTERS = {'─', '━', '═', '-'}
EXCLUDED_MARKDOWN_DIRECTORY_NAMES = frozenset({'node_modules', 'bin', 'obj'})
EXCLUDED_MARKDOWN_ROOT_DIRECTORIES = frozenset({'.venv', 'venv'})
CODE_QUALITY_CONFIG_FILE_NAME = '.code-quality.json'
FORMAT_MD_EXCLUDE_PATHS_KEY = 'formatMdExcludePaths'
MARKDOWNLINT_FALLBACK_PACKAGE = 'markdownlint-cli@0.44.0'

_FORMAT_MD_EXCLUDE_PATHS_CACHE: dict[str, frozenset[str]] = {}


def load_format_md_exclude_paths(repo_root: Path) -> frozenset[str]:
    """Return repository-relative Markdown paths excluded via ``.code-quality.json``.

    Reads ``formatMdExcludePaths`` from ``<repo_root>/.code-quality.json`` when
    that file exists; defaults to an empty set otherwise. Results are cached
    per repository root for the lifetime of the process.
    """
    cache_key = str(repo_root.resolve())
    if cache_key in _FORMAT_MD_EXCLUDE_PATHS_CACHE:
        return _FORMAT_MD_EXCLUDE_PATHS_CACHE[cache_key]

    excluded_paths: frozenset[str] = frozenset()
    config_path = repo_root.resolve() / CODE_QUALITY_CONFIG_FILE_NAME
    if config_path.is_file():
        config_document = None
        try:
            config_document = json.loads(config_path.read_text(encoding='utf-8'))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
            print(f"  Warning: could not read {CODE_QUALITY_CONFIG_FILE_NAME}: {error}")

        if isinstance(config_document, dict):
            raw_exclude_paths = config_document.get(FORMAT_MD_EXCLUDE_PATHS_KEY, [])
            if isinstance(raw_exclude_paths, list):
                excluded_paths = frozenset(
                    exclude_path.strip().removeprefix('./')
                    for exclude_path in raw_exclude_paths
                    if isinstance(exclude_path, str) and exclude_path.strip()
                )
            else:
                print(
                    f"  Warning: {FORMAT_MD_EXCLUDE_PATHS_KEY} in "
                    f"{CODE_QUALITY_CONFIG_FILE_NAME} must be a list of paths; ignoring it.")

    _FORMAT_MD_EXCLUDE_PATHS_CACHE[cache_key] = excluded_paths
    return excluded_paths


def fix_whitespace_only_lines(text: str) -> str:
    """Replace lines that contain only spaces/tabs with truly empty lines."""
    return re.sub(r'^[ \t]+\r?$', '', text, flags=re.MULTILINE)


def is_thematic_break_line(line: str) -> bool:
    """Return True when line is a thematic break such as ---, ***, or ___."""
    stripped_line = line.strip().replace(' ', '')
    if len(stripped_line) < 3:
        return False

    if stripped_line[0] not in {'-', '*', '_'}:
        return False

    return all(character == stripped_line[0] for character in stripped_line)


def is_markdown_structure_line(line: str) -> bool:
    """Return True when line starts a markdown structure that should keep line boundaries."""
    stripped_line = line.strip()

    if not stripped_line:
        return True

    return (
        bool(FENCE_PATTERN.match(line))
        or bool(TABLE_ROW_PATTERN.match(line))
        or bool(ATX_HEADING_PATTERN.match(line))
        or bool(SETEXT_HEADING_UNDERLINE_PATTERN.match(line))
        or is_thematic_break_line(line)
        or bool(LIST_MARKER_PATTERN.match(line))
        or bool(BLOCKQUOTE_PATTERN.match(line))
        or bool(REFERENCE_DEFINITION_PATTERN.match(line))
        or bool(INDENTED_CODE_BLOCK_PATTERN.match(line))
        or bool(HTML_BLOCK_PATTERN.match(line))
    )


def should_preserve_line_as_is(line: str) -> bool:
    """Return True when the line should keep original wrapping and indentation."""
    return is_markdown_structure_line(line) or line != line.lstrip()


def parse_list_item_line(line: str) -> tuple[str, str] | None:
    """Return (prefix, content) for a markdown list item line, or None when line is not a list item."""
    list_marker_match = LIST_MARKER_PATTERN.match(line)
    if not list_marker_match:
        return None

    prefix = list_marker_match.group(0)
    return prefix, line[len(prefix):].strip()


def is_list_item_continuation_line(line: str) -> bool:
    """Return True when line looks like wrapped content continuing a list item."""
    return bool(line) and line[0].isspace() and not is_markdown_structure_line(line) and parse_list_item_line(line) is None


def parse_front_matter_state(line: str, has_seen_non_empty_line: bool, in_front_matter: bool) -> tuple[bool, bool]:
    """Return (new_in_front_matter, boundary_detected_now) for YAML front matter."""
    stripped_line = line.strip()
    if in_front_matter:
        return (False, True) if stripped_line == '---' else (True, True)

    if not has_seen_non_empty_line and stripped_line == '---':
        return True, True

    return False, False


def handle_unwrap_code_block_line(
    line: str,
    fence_match: re.Match[str] | None,
    in_code_block: bool,
    current_fence_marker: str,
    result: list[str],
) -> tuple[bool, bool, str]:
    """Handle a line when unwrapping markdown if it opens or belongs to a fenced block."""
    if not in_code_block and not fence_match:
        return False, in_code_block, current_fence_marker

    if not in_code_block and fence_match:
        result.append(line)
        return True, True, fence_match.group(1)

    result.append(line)
    if is_fence_closing_line(line, fence_match, current_fence_marker):
        return True, False, ''

    return True, True, current_fence_marker


def flush_unwrap_buffers(result: list[str], paragraph_buffer: list[str], active_list_item_prefix: str | None, active_list_item_segments: list[str]) -> str | None:
    """Flush paragraph and list-item buffers into result and return cleared list prefix state."""
    if paragraph_buffer:
        result.append(' '.join(paragraph_buffer))
        paragraph_buffer.clear()

    if active_list_item_prefix and active_list_item_segments:
        result.append(f"{active_list_item_prefix}{' '.join(active_list_item_segments)}")

    active_list_item_segments.clear()
    return None


def handle_front_matter_line(
    line: str,
    has_seen_non_empty_line: bool,
    in_front_matter: bool,
    result: list[str],
    paragraph_buffer: list[str],
    active_list_item_prefix: str | None,
    active_list_item_segments: list[str],
) -> tuple[bool, bool, str | None]:
    """Handle YAML front matter boundaries and return (handled, new_in_front_matter, new_list_prefix)."""
    new_in_front_matter, front_matter_boundary_detected = parse_front_matter_state(
        line,
        has_seen_non_empty_line,
        in_front_matter,
    )
    if not front_matter_boundary_detected:
        return False, in_front_matter, active_list_item_prefix

    cleared_list_prefix = flush_unwrap_buffers(result, paragraph_buffer, active_list_item_prefix, active_list_item_segments)
    result.append(line)
    return True, new_in_front_matter, cleared_list_prefix


def handle_list_item_line(
    line: str,
    result: list[str],
    paragraph_buffer: list[str],
    active_list_item_prefix: str | None,
    active_list_item_segments: list[str],
) -> tuple[bool, str | None]:
    """Handle list item starts and continuation lines during paragraph unwrapping."""
    parsed_list_item = parse_list_item_line(line)
    if parsed_list_item is not None:
        active_list_item_prefix = flush_unwrap_buffers(result, paragraph_buffer, active_list_item_prefix, active_list_item_segments)
        active_list_item_prefix, list_item_content = parsed_list_item
        active_list_item_segments.append(list_item_content)
        return True, active_list_item_prefix

    if active_list_item_prefix is not None and is_list_item_continuation_line(line):
        active_list_item_segments.append(line.strip())
        return True, active_list_item_prefix

    if active_list_item_prefix is not None:
        active_list_item_prefix = flush_unwrap_buffers(result, paragraph_buffer, active_list_item_prefix, active_list_item_segments)

    return False, active_list_item_prefix


def unwrap_markdown_paragraphs(lines: list[str]) -> list[str]:
    """Unwrap hard-wrapped markdown prose paragraphs into single long lines."""
    result = []
    paragraph_buffer = []
    active_list_item_prefix = None
    active_list_item_segments = []
    in_code_block = False
    current_fence_marker = ''
    in_front_matter = False
    has_seen_non_empty_line = False

    for line in lines:
        stripped_line = line.strip()
        fence_match = FENCE_PATTERN.match(line)

        handled_front_matter, in_front_matter, active_list_item_prefix = handle_front_matter_line(
            line,
            has_seen_non_empty_line,
            in_front_matter,
            result,
            paragraph_buffer,
            active_list_item_prefix,
            active_list_item_segments,
        )
        if handled_front_matter:
            continue

        if not has_seen_non_empty_line and stripped_line:
            has_seen_non_empty_line = True

        if in_front_matter:
            active_list_item_prefix = flush_unwrap_buffers(result, paragraph_buffer, active_list_item_prefix, active_list_item_segments)
            result.append(line)
            continue

        handled_as_code_block, in_code_block, current_fence_marker = handle_unwrap_code_block_line(
            line,
            fence_match,
            in_code_block,
            current_fence_marker,
            result,
        )
        if handled_as_code_block:
            active_list_item_prefix = flush_unwrap_buffers(result, paragraph_buffer, active_list_item_prefix, active_list_item_segments)
            continue

        handled_list_item, active_list_item_prefix = handle_list_item_line(
            line,
            result,
            paragraph_buffer,
            active_list_item_prefix,
            active_list_item_segments,
        )
        if handled_list_item:
            continue

        if should_preserve_line_as_is(line):
            active_list_item_prefix = flush_unwrap_buffers(result, paragraph_buffer, active_list_item_prefix, active_list_item_segments)
            result.append(line)
            continue

        # Preserve explicit hard breaks (trailing two spaces or a trailing
        # backslash) instead of joining them into the unwrapped paragraph.
        if line.rstrip('\r\n').endswith('  ') or stripped_line.endswith('\\'):
            active_list_item_prefix = flush_unwrap_buffers(result, paragraph_buffer, active_list_item_prefix, active_list_item_segments)
            result.append(stripped_line + '  ' if line.rstrip('\r\n').endswith('  ') else stripped_line)
            continue

        paragraph_buffer.append(stripped_line)

    flush_unwrap_buffers(result, paragraph_buffer, active_list_item_prefix, active_list_item_segments)
    return result


def is_fence_closing_line(line: str, fence_match: re.Match[str] | None, current_fence_marker: str) -> bool:
    """Return True when line closes the currently open fenced block.

    A closing fence uses the same marker character at least as long as the
    opening fence and carries no info string (CommonMark): a ```` ```python ````
    line inside a code block does not close it.
    """
    if not fence_match or not current_fence_marker:
        return False
    stripped = line.strip()
    marker_char = current_fence_marker[0]
    run_length = len(stripped) - len(stripped.lstrip(marker_char))
    if run_length < len(current_fence_marker):
        return False
    return stripped[run_length:].strip() == ''


def flush_language_buffer(current_code_language: str | None, result: list[str], mermaid_buffer: list[str], text_buffer: list[str]) -> None:
    """Flush current buffered fenced-block content into result."""
    if current_code_language == 'mermaid' and mermaid_buffer:
        result.extend(normalize_mermaid_block(mermaid_buffer))
        mermaid_buffer.clear()
        return

    if current_code_language == 'text' and text_buffer:
        result.extend(text_buffer)
        text_buffer.clear()


def handle_transform_code_block_line(
    line: str,
    fence_match: re.Match[str] | None,
    current_fence_marker: str,
    current_code_language: str | None,
    result: list[str],
    mermaid_buffer: list[str],
    text_buffer: list[str],
) -> tuple[bool, str, str | None]:
    """Handle a line that belongs to an active fenced block in transform stage."""
    if is_fence_closing_line(line, fence_match, current_fence_marker):
        flush_language_buffer(current_code_language, result, mermaid_buffer, text_buffer)
        result.append(line)
        return False, '', None

    if current_code_language == 'mermaid':
        mermaid_buffer.append(line)
        return True, current_fence_marker, current_code_language

    if current_code_language == 'text':
        text_buffer.append(line)
        return True, current_fence_marker, current_code_language

    result.append(line)
    return True, current_fence_marker, current_code_language


def transform_markdown_lines(lines: list[str]) -> list[str]:
    """Apply fenced-block and table transformations to markdown lines."""
    result = []
    table_buffer = []
    in_code_block = False
    current_fence_marker = ''
    current_code_language = None
    mermaid_buffer = []
    text_buffer = []

    def flush_table_buffer() -> None:
        if table_buffer:
            result.extend(align_table(table_buffer))
            table_buffer.clear()

    for line in lines:
        fence_match = FENCE_PATTERN.match(line)

        if in_code_block:
            in_code_block, current_fence_marker, current_code_language = handle_transform_code_block_line(
                line,
                fence_match,
                current_fence_marker,
                current_code_language,
                result,
                mermaid_buffer,
                text_buffer,
            )
            continue

        if fence_match:
            flush_table_buffer()
            in_code_block = True
            current_fence_marker = fence_match.group(1)
            current_code_language = parse_fence_language(line)
            result.append(line)
            continue

        if TABLE_ROW_PATTERN.match(line):
            table_buffer.append(line)
            continue

        flush_table_buffer()
        result.append(line)

    flush_language_buffer(current_code_language, result, mermaid_buffer, text_buffer)
    flush_table_buffer()
    return result


def flush_ascii_warning_text_buffer(
    text_buffer: list[str],
    warnings: list[str],
    source_label: str,
    text_buffer_start_line: int,
) -> None:
    """Flush text-fence buffer and append warning when buffer contains a boxed ASCII diagram."""
    if text_buffer and text_block_contains_ascii_box_diagram(text_buffer):
        warnings.append(format_ascii_diagram_warning(source_label, text_buffer_start_line))
    text_buffer.clear()


def process_ascii_warning_scan_line(
    line: str,
    line_number: int,
    state: dict[str, str | int | bool | list[str]],
    source_label: str,
    warnings: list[str],
) -> None:
    """Advance boxed-ASCII warning scan state for one markdown line."""
    fence_match = FENCE_PATTERN.match(line)
    in_code_block = bool(state['in_code_block'])
    current_fence_marker = str(state['current_fence_marker'])
    current_code_language = state['current_code_language']
    text_buffer = state['text_buffer']

    if in_code_block and is_fence_closing_line(line, fence_match, current_fence_marker):
        if current_code_language == 'text':
            flush_ascii_warning_text_buffer(
                text_buffer,
                warnings,
                source_label,
                int(state['text_buffer_start_line']),
            )

        state['in_code_block'] = False
        state['current_fence_marker'] = ''
        state['current_code_language'] = None
        return

    if not in_code_block and fence_match:
        state['in_code_block'] = True
        state['current_fence_marker'] = fence_match.group(1)
        state['current_code_language'] = parse_fence_language(line)
        if state['current_code_language'] == 'text':
            state['text_buffer_start_line'] = line_number + 1
        return

    if in_code_block and current_code_language == 'text':
        text_buffer.append(line)


def find_ascii_diagram_warnings_in_lines(lines: list[str], source_label: str) -> list[str]:
    """Return boxed ASCII diagram warnings for already split markdown lines."""
    warnings = []
    state: dict[str, str | int | bool | list[str] | None] = {
        'in_code_block': False,
        'current_fence_marker': '',
        'current_code_language': None,
        'text_buffer': [],
        'text_buffer_start_line': 0,
    }

    for line_number, line in enumerate(lines, start=1):
        process_ascii_warning_scan_line(line, line_number, state, source_label, warnings)

    if state['current_code_language'] == 'text':
        flush_ascii_warning_text_buffer(
            state['text_buffer'],
            warnings,
            source_label,
            int(state['text_buffer_start_line']),
        )

    return warnings


def display_width(text: str) -> int:
    """Return the visual display width of a string, counting Wide/Fullwidth chars as 2.

    Combining marks count as 0. This is approximate for emoji ZWJ sequences.
    """
    width = 0
    for character in text:
        if unicodedata.combining(character):
            continue
        width += 2 if unicodedata.east_asian_width(character) in ('W', 'F') else 1
    return width


def split_table_row(line: str) -> list[str]:
    """Split a markdown table row into cells without the outer pipe markers.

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
    if parts and parts[0] == '':
        parts = parts[1:]
    if parts and parts[-1] == '':
        parts = parts[:-1]
    return parts


def is_separator_row(row: list[str]) -> bool:
    """Return True when a row is the markdown separator row."""
    return all(TABLE_SEPARATOR_PATTERN.match(cell) for cell in row)


def pad_table_rows(rows: list[list[str]], column_count: int) -> None:
    """Pad every row so all rows have the same number of columns."""
    for row in rows:
        row.extend([''] * (column_count - len(row)))


def calculate_column_widths(rows: list[list[str]], column_count: int) -> list[int]:
    """Determine the display width required for each table column."""
    column_widths = [1] * column_count
    for row in rows:
        if is_separator_row(row):
            continue

        for column_index, cell in enumerate(row):
            column_widths[column_index] = max(column_widths[column_index], display_width(cell.strip()))

    return [max(column_width, 3) for column_width in column_widths]


def format_separator_cell(cell: str, column_width: int) -> str:
    """Render a markdown separator cell while preserving alignment markers."""
    stripped_cell = cell.strip()
    if stripped_cell.startswith(':') and stripped_cell.endswith(':'):
        return ':' + '-' * (column_width - 2) + ':'
    if stripped_cell.startswith(':'):
        return ':' + '-' * (column_width - 1)
    if stripped_cell.endswith(':'):
        return '-' * (column_width - 1) + ':'
    return '-' * column_width


def format_content_cell(cell: str, column_width: int) -> str:
    """Render a markdown content cell padded to the requested display width."""
    stripped_cell = cell.strip()
    return stripped_cell + ' ' * (column_width - display_width(stripped_cell))


def format_table_row(row: list[str], column_widths: list[int]) -> str:
    """Render a markdown table row with aligned column separators."""
    row_is_separator = is_separator_row(row)
    formatted_cells = []

    for cell, column_width in zip(row, column_widths):
        if row_is_separator:
            formatted_cells.append(format_separator_cell(cell, column_width))
        else:
            formatted_cells.append(format_content_cell(cell, column_width))

    return '| ' + ' | '.join(formatted_cells) + ' |'


def align_table(lines: list[str]) -> list[str]:
    """Reformat markdown table rows so column separators align vertically."""
    rows = [split_table_row(line) for line in lines]

    if not rows:
        return lines

    column_count = max(len(row) for row in rows)
    pad_table_rows(rows, column_count)
    column_widths = calculate_column_widths(rows, column_count)

    return [format_table_row(row, column_widths) for row in rows]


def find_last_visible_character_index(text: str) -> int | None:
    """Return the index of the last non-whitespace character in text."""
    for index in range(len(text) - 1, -1, -1):
        if not text[index].isspace():
            return index
    return None


def parse_fence_language(line: str) -> str | None:
    """Return the normalized code-fence language, if present."""
    fence_match = FENCE_PATTERN.match(line)
    if not fence_match:
        return None

    stripped_line = line.strip()
    language_segment = stripped_line[len(fence_match.group(1)):].strip()
    if not language_segment:
        return None

    return language_segment.split(None, 1)[0].lower()


def detect_mermaid_diagram_type(lines: list[str]) -> str | None:
    """Return the Mermaid diagram type after skipping front matter and comments."""
    in_front_matter = False

    for line in lines:
        stripped_line = line.strip()

        if not stripped_line or stripped_line.startswith('%%'):
            continue

        if stripped_line == '---':
            in_front_matter = not in_front_matter
            continue

        if in_front_matter:
            continue

        return stripped_line.split(None, 1)[0].lower()

    return None


def normalize_mermaid_block(lines: list[str]) -> list[str]:
    """Normalize Mermaid label line breaks for supported diagram types."""
    diagram_type = detect_mermaid_diagram_type(lines)

    if diagram_type == CLASS_DIAGRAM_TYPE or diagram_type not in SUPPORTED_MERMAID_DIAGRAM_TYPES:
        return lines

    normalized_lines = []
    in_front_matter = False

    for line in lines:
        stripped_line = line.strip()

        if stripped_line == '---':
            in_front_matter = not in_front_matter
            normalized_lines.append(line)
            continue

        if in_front_matter or stripped_line.startswith('%%'):
            normalized_lines.append(line)
            continue

        normalized_line = line.replace('\\n', '<br/>')
        normalized_line = MERMAID_BRANCH_MARKER_PATTERN.sub(r'\1• ', normalized_line)
        normalized_lines.append(normalized_line)

    return normalized_lines


def is_ascii_box_border_line(line: str, left_characters: set[str], right_characters: set[str]) -> bool:
    """Return True when a line resembles an ASCII-style box border."""
    stripped_line = line.strip()
    last_visible_index = find_last_visible_character_index(stripped_line)
    if last_visible_index is None or not stripped_line:
        return False

    if stripped_line[0] not in left_characters or stripped_line[last_visible_index] not in right_characters:
        return False

    return any(character in ASCII_BOX_HORIZONTAL_CHARACTERS for character in stripped_line[1:last_visible_index])


def is_ascii_box_content_line(line: str) -> bool:
    """Return True when a line resembles the content row of an ASCII-style boxed diagram."""
    stripped_line = line.strip()
    last_visible_index = find_last_visible_character_index(stripped_line)
    if last_visible_index is None or not stripped_line:
        return False

    return (
        stripped_line[0] in ASCII_BOX_CONTENT_LEFT_CHARACTERS
        and stripped_line[last_visible_index] in ASCII_BOX_CONTENT_RIGHT_CHARACTERS
    )


def text_block_contains_ascii_box_diagram(lines: list[str]) -> bool:
    """Return True when a fenced text block looks like a boxed ASCII diagram."""
    has_border = False
    has_content = False

    for line in lines:
        if is_ascii_box_border_line(line, ASCII_BOX_TOP_LEFT_CHARACTERS, ASCII_BOX_TOP_RIGHT_CHARACTERS):
            has_border = True
            continue

        if is_ascii_box_border_line(line, ASCII_BOX_BOTTOM_LEFT_CHARACTERS, ASCII_BOX_BOTTOM_RIGHT_CHARACTERS):
            has_border = True
            continue

        if is_ascii_box_content_line(line):
            has_content = True

    return has_border and has_content


def format_ascii_diagram_warning(source_label: str, start_line: int) -> str:
    """Return the warning text for a boxed ASCII diagram."""
    return (
        f"{source_label}:{start_line} contains a boxed ASCII diagram in a ```text fence. "
        "Convert this block to a Mermaid diagram (usually flowchart or sequenceDiagram) "
        "and replace the ASCII art; format-md.py no longer auto-aligns boxed ASCII diagrams."
    )


def find_ascii_diagram_warnings(text: str, source_label: str) -> list[str]:
    """Return warnings for boxed ASCII diagrams inside fenced text blocks."""
    return find_ascii_diagram_warnings_in_lines(text.split('\n'), source_label)


def process_file(filepath: Path) -> bool:
    """Apply custom formatting to a single file. Returns True if modified."""
    try:
        original = filepath.read_text(encoding='utf-8')
    except (UnicodeDecodeError, PermissionError) as error:
        print(f"  Skipping {filepath}: {error}")
        return False

    text = fix_whitespace_only_lines(original)

    lines = unwrap_markdown_paragraphs(text.split('\n'))
    text = '\n'.join(transform_markdown_lines(lines))

    if text != original:
        filepath.write_text(text, encoding='utf-8')
        return True

    return False


def collect_ascii_diagram_warnings(repo_root: Path, markdown_files: list[Path]) -> list[str]:
    """Return boxed ASCII diagram warnings for the selected Markdown files."""
    ascii_diagram_warnings = []
    for filepath in markdown_files:
        source_label = str(filepath.relative_to(repo_root))
        try:
            text = filepath.read_text(encoding='utf-8')
        except (UnicodeDecodeError, PermissionError) as error:
            print(f"  Skipping {source_label}: {error}")
            continue

        ascii_diagram_warnings.extend(find_ascii_diagram_warnings(text, source_label))

    return ascii_diagram_warnings


def should_exclude_markdown_path(repo_root: Path, markdown_file: Path) -> bool:
    """Return True when a Markdown file should be excluded from repo-wide formatting and linting."""
    try:
        relative_markdown_path = markdown_file.resolve().relative_to(repo_root.resolve())
    except ValueError:
        return False

    relative_parts = relative_markdown_path.parts
    if not relative_parts:
        return False

    if relative_parts[0] in EXCLUDED_MARKDOWN_ROOT_DIRECTORIES:
        return True

    if any(path_part in EXCLUDED_MARKDOWN_DIRECTORY_NAMES for path_part in relative_parts):
        return True

    return relative_markdown_path.as_posix() in load_format_md_exclude_paths(repo_root)


def discover_markdown_files(repo_root: Path) -> list[Path]:
    """Return every Markdown file under the repository root in stable order."""
    return sorted(
        markdown_file
        for markdown_file in repo_root.rglob('*.md')
        if not should_exclude_markdown_path(repo_root, markdown_file)
    )


def find_repo_root(start: Path) -> Path:
    """Walk up from start until a .git or .markdownlint.json is found."""
    for directory in [start.resolve(), *start.resolve().parents]:
        if (directory / '.git').exists() or (directory / '.markdownlint.json').exists():
            return directory
    return start.resolve()


def resolve_path_argument(argument: str, base_path: Path) -> Path:
    """Resolve a CLI path argument relative to the supplied base path."""
    path_argument = Path(argument)
    if path_argument.is_absolute():
        return path_argument.resolve()

    return (base_path / path_argument).resolve()


def is_path_within_directory(path_to_check: Path, directory_path: Path) -> bool:
    """Return True when the candidate path is contained within the directory path."""
    try:
        path_to_check.relative_to(directory_path)
        return True
    except ValueError:
        return False


def resolve_target_markdown_files(repo_root: Path, file_arguments: list[str], resolution_base_path: Path) -> list[Path]:
    """Resolve explicit Markdown file arguments relative to the supplied repository root."""
    resolved_markdown_files = []
    seen_markdown_files = set()

    for file_argument in file_arguments:
        resolved_file_path = resolve_path_argument(file_argument, resolution_base_path)

        if resolved_file_path.suffix.lower() != '.md':
            print(f"  Skipping non-Markdown target: {file_argument}")
            continue

        if not is_path_within_directory(resolved_file_path, repo_root):
            print(f"  Skipping out-of-repo target: {file_argument}")
            continue

        if not resolved_file_path.exists():
            print(f"  Skipping missing Markdown file: {resolved_file_path.relative_to(repo_root)}")
            continue

        if should_exclude_markdown_path(repo_root, resolved_file_path):
            print(f"  Skipping excluded Markdown target: {resolved_file_path.relative_to(repo_root)}")
            continue

        if resolved_file_path in seen_markdown_files:
            continue

        seen_markdown_files.add(resolved_file_path)
        resolved_markdown_files.append(resolved_file_path)

    return resolved_markdown_files


def resolve_cli_scope(start: Path, arguments: list[str]) -> tuple[Path, list[Path]]:
    """Resolve the repository root and Markdown files selected by the CLI arguments."""
    if not arguments:
        repo_root = find_repo_root(start)
        return repo_root, discover_markdown_files(repo_root)

    first_argument_path = resolve_path_argument(arguments[0], start)

    if len(arguments) == 1 and first_argument_path.is_dir():
        repo_root = find_repo_root(first_argument_path)
        return repo_root, discover_markdown_files(repo_root)

    if first_argument_path.is_dir():
        repo_root = find_repo_root(first_argument_path)
        return repo_root, resolve_target_markdown_files(repo_root, arguments[1:], repo_root)

    repo_root = find_repo_root(first_argument_path)
    return repo_root, resolve_target_markdown_files(repo_root, arguments, start)


def markdownlint_available() -> bool:
    """Return True when markdownlint is available on PATH."""
    return shutil.which('markdownlint') is not None


def probe_markdownlint_command(repo_root: Path, command: list[str]) -> tuple[bool, str]:
    """Return whether a markdownlint command starts successfully, plus captured output when it fails."""
    result = subprocess.run(
        [*command, '--version'],
        cwd=repo_root,
        capture_output=True,
        text=True,
    )
    output = (result.stdout + result.stderr).strip()
    return result.returncode == 0, output


def is_known_node18_markdownlint_runtime_crash(command_output: str) -> bool:
    """Return True when command output matches the noisy Node 18 regex-flag crash from newer global markdownlint installs."""
    return 'string-width/index.js' in command_output and 'Invalid regular expression flags' in command_output


def resolve_markdownlint_command(repo_root: Path) -> list[str] | None:
    """Return the preferred markdownlint command, falling back to a Node-18-compatible npm exec package when needed."""
    global_markdownlint_probe_output = ''
    global_markdownlint_probe_known_runtime_crash = False

    if markdownlint_available():
        global_markdownlint_command = ['markdownlint']
        is_global_command_usable, global_command_output = probe_markdownlint_command(
            repo_root,
            global_markdownlint_command,
        )
        if is_global_command_usable:
            return global_markdownlint_command

        global_markdownlint_probe_output = global_command_output
        global_markdownlint_probe_known_runtime_crash = is_known_node18_markdownlint_runtime_crash(global_command_output)

    if shutil.which('npm') is None:
        if global_markdownlint_probe_output:
            print(global_markdownlint_probe_output)
        return None

    fallback_markdownlint_command = [
        'npm',
        'exec',
        '--yes',
        f'--package={MARKDOWNLINT_FALLBACK_PACKAGE}',
        '--',
        'markdownlint',
    ]
    is_fallback_command_usable, fallback_command_output = probe_markdownlint_command(
        repo_root,
        fallback_markdownlint_command,
    )
    if is_fallback_command_usable:
        if markdownlint_available():
            print(f"Using npm exec {MARKDOWNLINT_FALLBACK_PACKAGE} for markdownlint commands.")
        return fallback_markdownlint_command

    if global_markdownlint_probe_output:
        print(
            f"Warning: global markdownlint failed to start; retrying with npm exec {MARKDOWNLINT_FALLBACK_PACKAGE}.")
        if not global_markdownlint_probe_known_runtime_crash:
            print(global_markdownlint_probe_output)

    print(f"Error: npm exec {MARKDOWNLINT_FALLBACK_PACKAGE} failed to start.")
    if fallback_command_output:
        print(fallback_command_output)

    return None


def run_markdownlint(repo_root: Path, markdown_files: list[Path], fix: bool, markdownlint_command: list[str]) -> int:
    """Run markdownlint for the selected Markdown files."""
    command = markdownlint_command.copy()
    if fix:
        command.append('--fix')

    if not markdown_files:
        return 0

    command.extend(str(markdown_file) for markdown_file in markdown_files)
    result = subprocess.run(command, cwd=repo_root, capture_output=True, text=True)
    output = (result.stdout + result.stderr).strip()
    if output:
        print(output)

    return result.returncode


def run_markdownlint_steps(repo_root: Path, markdown_files: list[Path], markdownlint_command: list[str]) -> int:
    """Run markdownlint fix and follow-up validation steps."""
    print("Step 3: Running markdownlint --fix...")
    fix_return_code = run_markdownlint(repo_root, markdown_files, fix=True, markdownlint_command=markdownlint_command)
    if fix_return_code == 0:
        print("  Done.\n")
    else:
        print("  markdownlint --fix completed with remaining issues.\n")

    print("Step 4: Checking for remaining issues...")
    return_code = run_markdownlint(repo_root, markdown_files, fix=False, markdownlint_command=markdownlint_command)
    if return_code == 0:
        print("  All clean!")
    else:
        print("\n  The issues above require manual fixes.")

    return return_code


def main() -> int:
    """Apply markdown formatting fixes, then report remaining manual follow-up."""
    repo_root, markdown_files = resolve_cli_scope(Path.cwd(), sys.argv[1:])
    print(f"Repository root: {repo_root}\n")

    print("Step 1: Applying custom fixes (whitespace-only lines, prose line unwrapping, Mermaid label breaks, table alignment)...")
    fixed_count = 0
    for filepath in markdown_files:
        if not is_path_within_directory(filepath.resolve(), repo_root.resolve()):
            print(f"  Skipping {filepath}: outside repository root {repo_root}")
            continue
        if process_file(filepath):
            print(f"  Fixed: {filepath.relative_to(repo_root)}")
            fixed_count += 1

    if fixed_count:
        print(f"  {fixed_count} file(s) updated.\n")
    else:
        print("  No changes needed.\n")

    print("Step 2: Checking for boxed ASCII diagrams that should be transformed into Mermaid...")
    ascii_diagram_warnings = collect_ascii_diagram_warnings(repo_root, markdown_files)

    if ascii_diagram_warnings:
        print(f"  Found {len(ascii_diagram_warnings)} boxed ASCII diagram block(s) that should be converted to Mermaid:")
        for warning in ascii_diagram_warnings:
            print(f"  - {warning}")
        print()
    else:
        print("  No boxed ASCII diagrams found.\n")

    markdownlint_command = resolve_markdownlint_command(repo_root)
    if markdownlint_command is None:
        print(
            f"Error: no usable markdownlint command is available. Install a working global markdownlint or ensure npm can run {MARKDOWNLINT_FALLBACK_PACKAGE}.")
        return 1

    return run_markdownlint_steps(repo_root, markdown_files, markdownlint_command)


if __name__ == '__main__':
    raise SystemExit(main())
