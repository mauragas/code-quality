---
name: markdown-formatting
description: >-
  Format and lint Markdown with the synced generic formatter
  (scripts/format-md.py) and the docs-and-lint workflow. Use
  whenever creating or editing .md files, tables, or Mermaid
  diagrams in a Track 2 consumer repo, or when CI reports
  formatter or markdownlint failures on docs.
---

# Markdown formatting — synced formatter pipeline

Use this when a task creates or edits Markdown in a repository that has received Track 2 synced assets. The committed form of every synced `.md` file is exactly what `scripts/format-md.py` produces; hand-wrapped prose will be rewritten by the formatter and then fail the CI stability check.

## The pipeline

`scripts/format-md.py` (generic, synced to every consumer) runs:

1. Whitespace-only lines become truly empty lines.
2. Prose paragraphs and list items are unwrapped to single lines; explicit hard breaks (trailing two spaces or a trailing backslash) are preserved.
3. Mermaid block labels are normalized (`\n` becomes `<br/>`, boxed branch markers become compact bullets) for supported diagram types.
4. Table column separators are aligned vertically, using code-span/escape/link-aware pipe splitting.
5. `markdownlint --fix`, then a markdownlint check whose exit code propagates. Missing `markdownlint` is an error (exit 1), matching CI.

## Usage

```bash
python3 scripts/format-md.py                  # whole repo
python3 scripts/format-md.py docs/guide.md    # specific files
```

Repo-wide runs exclude `.git`, `node_modules`, `bin`, `obj`, `.venv`, and venv roots. Individual files can be excluded via an optional `.code-quality.json` at the repo root: `{"formatMdExcludePaths": ["generated/…"]}`.

## Guardrails

- Do not hand-wrap paragraphs to 80 columns. Unwrapped single lines are the canonical form. If markdownlint reports MD013 on formatter output, the repo's `.markdownlint*` config is misaligned with the unwrap pipeline — fix the config (line-length) rather than rewrapping files the formatter will only unwrap again.
- Boxed ASCII diagrams inside ```text fences are reported as warnings, not auto-fixed. Convert them to Mermaid (`flowchart` or `sequenceDiagram`) and replace the ASCII art.
- The specialized formatter at `format-markdown/format-md.py` (Q&A structure, DP-420 anchors) belongs only to the learning repository it was built for. Consumers use the generic `scripts/format-md.py`.
- This skill covers formatting mechanics only. The always-run gate — resolve every markdownlint finding in touched files, never claim lint-clean without running the check — lives in the `vscode-workflow` skill.

## Verify

- Run `python3 scripts/format-md.py <touched files>` twice: the second run must report no changes (idempotent), which is what the `docs-and-lint` workflow enforces with `git diff --exit-code` after formatting.
- Run markdownlint under the repo's own config and resolve all findings; report pre-existing findings explicitly instead of claiming clean.
