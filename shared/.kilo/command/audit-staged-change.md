---
description: "Audit only staged git changes using the canonical audit rubric in audit-current-repository."
agent: reviewer
---

# Audit Staged Change

Audit only the currently staged local git changes as if they are going final to production with no further audit cycles. Do not edit files unless the user separately asks for a fix.

Load and apply the `clean-architecture-check` and `coding-architecture-conventions` skills when the change touches project boundaries or adds concepts.

Apply the canonical audit rubric, severity definitions, and output format in `.kilo/command/audit-current-repository.md` (the **Requirements** section — exhaustive, unfiltered, `[Severity | File/Line | Description | Fix]` findings ordered by severity, three internal passes — and the **Output format** section's severity labels) to this scope, instead of restating them here. Use the repo's criteria from `AGENTS.md`, its `.kilo/` instructions, and matching skills as that rubric directs.

Establish the authoritative audit scope from staged changes only: prefer the VS Code Source Control view (`Ctrl+Shift+G`) and diffs under **Staged Changes**, or use `git diff --staged` (equivalently `git diff --cached`) as the command-line fallback. Use local staged git state as the source of truth; do not include unstaged or untracked changes.

If no files are staged, explicitly say there is no staged diff to audit.

If staged and unstaged edits coexist in the same file, audit only staged hunks and explicitly call out that unstaged hunks were excluded.

Assume the reader will fix everything in one shot. Do not save issues for a "next audit."

If the change is docs-only or customization-only, keep the audit scoped accordingly instead of inventing unrelated code issues.

End with a brief change summary after the findings, plus any remaining host/device or preview verification gaps.

## Input

User input / arguments: $ARGUMENTS
