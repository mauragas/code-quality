---
description: "Audit a pull request change using the canonical audit rubric in audit-current-repository, with PR tooling for metadata only."
agent: reviewer
---

# Audit PR Change

Audit the pull request described in the user's additional text. Audit the change as if it is going final to production with no further audit cycles. Do not edit files unless the user separately asks for a fix.

Load and apply the `clean-architecture-check` and `coding-architecture-conventions` skills when the change touches project boundaries or adds concepts.

Apply the canonical audit rubric, severity definitions, and output format in `.kilo/command/audit-current-repository.md` (the **Requirements** section — exhaustive, unfiltered, `[Severity | File/Line | Description | Fix]` findings ordered by severity, three internal passes — and the **Output format** section's severity labels) to this scope, instead of restating them here. Use the repo's criteria from `AGENTS.md`, its `.kilo/` instructions, and matching skills as that rubric directs.

When auditing a pull request:

- Use GitHub PR tooling only for metadata and discussion context such as PR number, title/body, base branch, unresolved review threads, and status checks. Prefer the VS Code GitHub Pull Requests extension workflow for reading the active PR; use read-only `gh pr view` output only as a fallback when extension state is unavailable (see the `address-pr-comments` skill).
- Establish the authoritative audit scope from local git history on the checked-out branch compared with the local base branch, preferably the PR base branch when known, for example `git diff <base-branch>...HEAD`.
- Do not fetch or pull from GitHub just to compute that diff, and do not treat the PR changed-files view as the source of truth.
- If the local base branch is missing or may be stale, or the workspace is not on the PR branch tip or has unrelated dirty changes, call out the resulting audit-scope ambiguity explicitly.

Assume the reader will fix everything in one shot. Do not save issues for a "next audit."

If the change is docs-only or customization-only, keep the audit scoped accordingly instead of inventing unrelated code issues.

End with a brief change summary after the findings, plus any remaining host/device or preview verification gaps.

## Input

User input / arguments: $ARGUMENTS
