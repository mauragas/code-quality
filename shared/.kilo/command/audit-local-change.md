---
description: "Audit a local branch change against the base branch using the canonical audit rubric in audit-current-repository."
agent: reviewer
---

# Audit Local Change

Compare the current branch with the base branch and audit the change as if it is going final to production with no further audit cycles. Do not edit files unless the user separately asks for a fix.

Load and apply the `clean-architecture-check` and `coding-architecture-conventions` skills when the change touches project boundaries or adds concepts.

Apply the canonical audit rubric, severity definitions, and output format in `.kilo/command/audit-current-repository.md` (the **Requirements** section — exhaustive, unfiltered, `[Severity | File/Line | Description | Fix]` findings ordered by severity, three internal passes — and the **Output format** section's severity labels) to this scope, instead of restating them here. Use the repo's criteria from `AGENTS.md`, its `.kilo/` instructions, and matching skills as that rubric directs.

Establish the authoritative audit scope from local git history on the checked-out branch compared with the local base branch, for example `git diff <base>...HEAD` (`main` is the usual default base, not a hard-coded rule). Use local git history as the source of truth; do not treat IDE or hosted changed-files views as authoritative, and do not fetch or pull just to compute that diff.

If the local base branch is missing or may be stale, or the workspace is not on the branch tip or has unrelated dirty changes, call out the resulting audit-scope ambiguity explicitly.

Assume the reader will fix everything in one shot. Do not save issues for a "next audit."

If the change is docs-only or customization-only, keep the audit scoped accordingly instead of inventing unrelated code issues.

End with a brief change summary after the findings, plus any remaining host/device or preview verification gaps.

## Input

User input / arguments: $ARGUMENTS
