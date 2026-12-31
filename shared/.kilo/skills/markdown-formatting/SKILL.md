---
name: markdown-formatting
description: >-
  Format and lint Markdown with the installed format-md CLI
  (pip-installable from scripts/format-markdown/) and the docs-and-lint
  workflow. Use whenever creating or editing .md files, tables,
  or Mermaid diagrams, or when CI reports formatter or
  markdownlint failures on docs.
---

# Markdown formatting — installed formatter CLI

Use this when a task creates or edits Markdown. Always run the installed `format-md` command on every touched `.md` file before finishing; hand-formatting will be rewritten by the formatter and then fail the CI stability check. The always-format rule also lives in `AGENTS.md` and in `.kilo/rules/instructions/documentation.instructions.md`.

## Install and usage

```bash
./scripts/format-markdown/install.sh   # once, from a code-quality clone (prefers pipx, falls back to pip --user; safe to rerun)
format-md docs/guide.md        # specific files
format-md                      # whole repository
```

Run `format-md` with the working directory inside the target repository.

## Guardrails

- Do not hand-format Markdown to imitate the output. Edit the content, then run `format-md` and commit its result.
- If markdownlint reports MD013 on formatter output, the repo's `.markdownlint*` config is misaligned with the formatter — fix the config (line-length) rather than rewrapping files.
- Boxed ASCII diagrams inside ```text fences are not auto-fixed by the generic pipeline. Convert them to Mermaid (`flowchart` or `sequenceDiagram`) and replace the ASCII art.
- The installed `format-md` CLI is the formatter in every repository that uses this skill. Do not invoke a repository-local formatter script instead. Repo-wide runs exclude `.git`, `node_modules`, `bin`, `obj`, `.venv`, and venv roots.
- This skill covers formatting mechanics. The always-run gate — resolve every markdownlint finding in touched files, never claim lint-clean without running the check — lives in the `vscode-workflow` skill and in `AGENTS.md`.

## Verify

- Check the `format-md` output and exit code. Fix every error it reports and rerun until the run is clean. Run `format-md <touched files>` twice: the second run must report no changes (idempotent).
- Run markdownlint under the repo's own config and resolve all findings; report pre-existing findings explicitly instead of claiming clean.
