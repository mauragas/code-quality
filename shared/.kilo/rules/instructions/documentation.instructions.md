---
description: "Use when editing README files, architecture, development, product, legal, release, or plan documentation."
applyTo: "**/*.md"
---

# Documentation instructions

- User-facing docs (`README.md`, `docs/**/*.md`) describe the product and system as they are today. Avoid stale terminology that describes retired platforms, hosts, or add-ons unless a document is explicitly about migration history.
- Keep code examples minimal but complete enough to paste. Do not document a fixture/seed/helper as if it exists unless it is checked in.
- Architecture claims must match the code; update docs in the same change that alters behavior.
- `AGENTS.md` stays short (directives only); depth lives in `.kilo/` instructions and skills. A repo with a synced `AGENTS.md` from the shared assets keeps the same split.
- Instruction, skill, command, and agent files live under `.kilo/` for Kilo (single source of truth for agent customization); `.github/` holds GitHub Actions workflows only.
- Screenshots live under `docs/images/` once captured; reference them with relative paths.
- Always format every touched `.md` file with the installed CLI before finishing: run `format-md <touched files>` with the working directory inside the repository (install `format-md` once first; see the `markdown-formatting` skill). Run the command twice and require the second run to report no changes. Do not hand-format Markdown.
