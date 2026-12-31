---
description: "Audit the current repository code on disk (not a branch/PR diff) for correctness, architecture, data durability, security, tests, and docs, using the canonical audit rubric."
agent: reviewer
---

# Audit Current Repository

Audit the repository code as it exists on disk. This is a current-state codebase audit — not a branch-change audit, not a pull-request audit, not a local diff review. Do not edit files unless the user separately asks for a fix.

If the user's additional text names a focus area, project, folder, file set, or concern, audit that current on-disk scope. Otherwise audit as broadly as practical, prioritizing `src/`, `tests/`, `docs/`, `.github/workflows/`, `Directory.Build.props`, and `.kilo/` configuration that affects runtime, validation, or developer workflows.

Load and apply the `clean-architecture-check` and `coding-architecture-conventions` skills when the audit touches project boundaries or new abstractions.

## Scope rules

- Do not establish scope from PR metadata, GitHub changed-files views, `git diff`, `git status`, staged or unstaged changes, branch comparisons, or base-branch comparisons.
- Do not fetch, pull, or compare branches to determine audit scope.
- Do not treat current local changes as the audit boundary. Audit the codebase state, not the change set.
- You may inspect repository structure, source files, tests, build/test configuration, dependency manifests, documentation, and `.kilo/` customizations when relevant to current-state code quality.
- If the requested scope exceeds available time/context, state the exact audited scope and remaining unaudited areas instead of implying full coverage.

## Requirements

Your response must:

- Be exhaustive within the audited scope — report every issue found, from critical bugs to minor nitpicks.
- Not filter by severity; do not skip small issues because larger issues exist.
- Cover logic correctness, edge cases, error handling, security, performance, naming/readability, duplication, type safety, nullability/outcome modeling, data durability (atomic writes, optimistic concurrency, migration safety), and test gaps.
- Be structured so each issue includes `[Severity | File/Line | Description | Fix]`, findings first ordered by severity.
- Use the target repo's criteria from `AGENTS.md`, its `.kilo/` instructions, and matching skills. Do not substitute a generic checklist for evidence from the code.
- Prefer concrete, evidence-backed findings with file paths and line numbers. Do not invent findings for unaudited files.

Do three internal passes before responding:

1. Correctness and durability: does the code do what it is supposed to? Atomic/transactional writes, revision and optimistic-concurrency handling, stable identities, derived-not-persisted projections, versioned migration safety (append-only steps, copy-forward, never reseed over a present database, downgrade refusal). Also error handling, type safety, security (path traversal in imported files, unsanitized markdown/HTML, unvalidated input at file/browser/http borders, exposed secrets, insecure dependencies), and owner/data isolation.
2. Readability and architecture: can a new contributor understand this in one pass? Clear naming, comments that explain why, one-purpose methods, no business logic in UI components, dependency direction inward (ports in inner layers; adapters/hosts outward), no `new` adapters inside services/components, explicit non-nullable models normalized at the edge, typed outcomes instead of `null`/sentinels/exceptions for expected branches, no nested ternaries. Apply the simplicity gate from the `coding-architecture-conventions` skill, flagging violations with a simpler-shape fix.
3. Tests, performance, and docs: meaningful happy-path, edge-case, and failure-mode tests rather than coverage padding; host/device verification gaps for persistence, schema, bootstrapping, or host wiring that automated tests cannot see; realistic performance risks only (repeated enumeration, N+1 queries, unnecessary large-data loops, missing indexes when evidence supports it); documentation drift between docs, `AGENTS.md`, `.kilo/` customizations, and the code.

Assume the reader will fix everything in one shot. Do not save issues for a later audit.

## Output format

Start with the audited scope and confidence level. Then list findings grouped by severity using this exact issue shape:

```markdown
- [Severity | File/Line | Description | Fix]
```

Use these severity labels consistently within one report:

- `Critical` — data loss or corruption, migration data loss, cross-owner data leak, path-traversal escape, secret exposure, or production-breaking correctness issue.
- `High` — bug, invalid architecture boundary, unsafe error handling, non-atomic write, or behavior that will likely fail.
- `Medium` — maintainability, test-coverage gap, documentation drift, realistic performance risk, or convention deviation.
- `Low` — small readability, naming, consistency, or cleanup issue with limited blast radius.
- `Nit` — trivial issue (pure naming, spacing, wording, or formatting) with no behavior risk.

If no issues are found, say so explicitly and summarize what was checked.

## Input

User input / arguments: $ARGUMENTS
