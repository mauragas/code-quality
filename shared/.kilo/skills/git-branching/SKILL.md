---
name: git-branching
description: >-
  Name, create, and maintain Git branches following a short-lived,
  trunk-based convention. Use when starting any unit of work, when
  asked what to name a branch, when choosing a branch base or prefix,
  or when a branch name, scope segment, or lifetime needs a decision.
---

# Git branching

Use short-lived branches off a protected trunk. Give every branch one prefix, an optional scope, and one short slug. Name the branch before work starts. Do not start work on `main` (or `master`).

## Core rules

- Keep branches short-lived. Aim to merge within days, not weeks. Split large work into stacked or sequential branches instead of one long-lived branch.
- Give each branch exactly one concern: one feature, one fix, one refactor, one chore. Do not mix unrelated changes on one branch.
- Branch from an up-to-date base. Default base is `main`. Use `develop` or a release branch only when the repo actually uses Gitflow-style long-lived branches.
- Never commit directly to a protected branch (`main`, `master`, `develop`, `release/*`). Merge through a pull request with review and CI green.
- Delete the branch after merge. Prune stale local branches before starting new work.
- Never reuse a merged or deleted branch name for new work. Pick a new slug.

## Naming scheme

Format: `<type>/[<scope>/]<slug>[-<issue>]`

- `<type>` is one prefix from the table below. Always lowercase.
- `[<scope>/]` is optional. Add the scope segment only when the repo hosts more than one app, extension, or deployable unit and the slug alone is ambiguous. Omit the scope in a single-purpose repo.
- `<slug>` is a short kebab-case summary of the work, ideally 2–5 words. Describe the outcome, not the author, date, or status.
- `[-<issue>]` is optional. Append the tracker issue number last when the repo tracks issues, for example `login-42`. Omit the number when no issue exists; never invent one.

| Type prefix | Use for                                                         | Example                          |
| ----------- | --------------------------------------------------------------- | -------------------------------- |
| `feature/`  | New user-visible capability                                     | `feature/export-invoices`        |
| `fix/`      | Bug fix for existing behavior                                   | `fix/login-redirect-loop`        |
| `hotfix/`   | Urgent fix to a released version, branched from the release tag | `hotfix/1.4.1-session-timeout`   |
| `refactor/` | Behavior-preserving restructuring                               | `refactor/extract-order-service` |
| `chore/`    | Tooling, dependency, CI, or housekeeping work                   | `chore/upgrade-dotnet-sdk`       |
| `docs/`     | Documentation-only change                                       | `docs/branching-guide`           |
| `test/`     | Test-only change                                                | `test/invoice-export-cases`      |
| `spike/`    | Time-boxed investigation; delete or convert, do not merge as-is | `spike/evaluate-queue-library`   |
| `release/`  | Release preparation branch (long-lived; see below)              | `release/1.5.0`                  |

### The scope segment

The scope names the affected app, extension, or component. It is a routing hint, not a second slug. Keep it to one kebab-case segment.

```text
feature/<feature-name>                        single-purpose repo
feature/<app-or-extension>/<feature-name>     multi-app repo or monorepo
fix/<app-or-extension>/<slug>                 same rule for fixes
```

Examples:

| Repo shape                                  | Branch name                                 |
| ------------------------------------------- | ------------------------------------------- |
| Single app                                  | `feature/dark-mode-toggle`                  |
| Monorepo with web app and VS Code extension | `feature/vscode-extension/dark-mode-toggle` |
| Monorepo with web app and API               | `feature/api/rate-limiting`                 |
| Monorepo, shared library                    | `feature/shared/export-helpers`             |
| Fix in one app of many                      | `fix/mobile/sync-conflict-on-retry`         |
| Fix with tracked issue                      | `fix/web/login-redirect-loop-42`            |

Rules for the scope segment:

1. Include the scope only when readers must disambiguate. If every branch in the repo targets the same app, drop the scope from all names; a constant segment adds noise.
2. Use the repo's existing top-level folder or deployable name as the scope. Do not invent a synonym for the same app.
3. Keep at most one scope segment. For nested apps, use the outermost deployable, for example `feature/vscode-extension/settings-sync`, not `feature/editor/extension/settings/sync`.
4. Never put a person name, machine name, or private codename in the scope or slug.

### Long-lived branches

Keep the set of long-lived branches minimal. Prefer trunk-based development: only `main` is long-lived, and every other branch is short-lived.

When the repo needs them, use exactly these names:

- `main` — always releasable trunk. Protect it; require pull request, review, and green CI.
- `develop` — integration branch, only under Gitflow. Short-lived branches target `develop`; `develop` merges to `main` through a release.
- `release/<version>` — cut from `develop` (or `main`) when feature freeze starts. Accept only release fixes and version bumps. Merge to `main` (and back to `develop` under Gitflow), tag the merge, then delete the release branch.
- Hotfixes branch from the release tag or `main`, never from a feature branch. Name them `hotfix/<version>-<slug>`, merge back to `main` and to any active long-lived branch that lacks the fix.

## Choose the name

Apply these steps in order before creating the branch:

1. Confirm the base branch is protected trunk (`main`, or the repo's integration branch). Stop and ask if the base is unclear.
2. Pick the type prefix from the work intent: new capability `feature/`, defect `fix/`, urgent release defect `hotfix/`, restructuring without behavior change `refactor/`, tooling `chore/`, docs-only `docs/`, tests-only `test/`, investigation `spike/`.
3. Decide on the scope segment. Include it only for a multi-app repo where the slug does not identify the app. Use one existing top-level name.
4. Write the slug from the outcome in kebab-case. Trim filler words (`add`, `the`, `a`) when the type prefix already says it, for example `feature/export-invoices`, not `feature/add-the-invoice-export-feature`.
5. Append `-<issue>` last, only when a real issue number exists.
6. Validate the full name. It must match `^[a-z0-9]+(-[a-z0-9]+)*(/[a-z0-9]+(-[a-z0-9]+)*)*$` with no trailing slash and no consecutive slashes. Run `git check-ref-format --branch <name>` and fix every error it reports.

Anti-patterns — rename before pushing:

- Person or status names: `john/feature`, `my-branch`, `wip-login`, `feature/final-v2`.
- Dates or versions on short-lived branches: `feature/login-2026-01-15`. Dates and versions belong only on `release/` and `hotfix/`.
- Uppercase, spaces, and underscores as word separators. Use kebab-case: `feature/dark-mode-toggle`, not `feature/Dark_Mode Toggle`.
- Multiple concerns in one slug: `feature/login-and-settings-redesign`. Split into two branches.
- Reused names after merge or delete. Pick a fresh slug.

## Create the branch

Risk first: creating a branch from a stale base hides conflicts until review. Fetch and branch from the current base.

1. Check the working tree is clean or that uncommitted work belongs on the new branch. Run `git status`.
2. Fetch the latest base:

   ```bash
   git fetch origin
   ```

3. Create the branch from the up-to-date base:

   ```bash
   git checkout -b feature/<scope>/<slug> origin/main
   ```

4. Push with upstream tracking on the first push only:

   ```bash
   git push -u origin HEAD
   ```

For worktree or parallel work, create one branch per worktree. Never check out the same branch in two worktrees at once. Prefer the tool's own worktree flow when the environment provides one; do not create a worktree unless the user asks.

## Keep the branch current

1. Rebase onto the base regularly during the branch lifetime, at least before opening or updating a pull request:

   ```bash
   git fetch origin
   git rebase origin/main
   ```

2. Resolve conflicts commit by commit. Rerun the affected tests after every conflict resolution. Do not resolve by discarding the other side wholesale without reading both versions.
3. Rebase freely on a branch only you push to. Coordinate before rebasing a shared branch: rewriting pushed history visible to collaborators breaks their clones. Use `--force-with-lease`, never plain `--force`, when a coordinated rewrite is unavoidable:

   ```bash
   git push --force-with-lease
   ```

4. Prefer rebase for a clean linear history on short-lived branches. Use a merge commit only when the repo's pull request settings require merge commits or the team explicitly merges the base in.
5. Open a draft pull request early for long or risky work. Update it as the branch moves; request review only when CI is green and the branch is current with the base.

## Finish and clean up

1. Merge through the pull request. Do not merge locally with a fast-forward that bypasses review or CI.
2. Delete the remote branch after merge (the pull request UI or `git push origin --delete <branch>`). Delete the local branch and prune:

   ```bash
   git checkout main
   git pull --ff-only
   git branch -d <branch>
   git fetch --prune
   ```

3. Never force-delete (`git branch -D`) a branch with unmerged commits without confirming the work is abandoned or superseded. List the commits first: `git log main..<branch> --oneline`.
4. Convert or delete `spike/` branches at the time-box end. Do not merge spike code as product code; reimplement the validated approach on a fresh `feature/` branch.

## Summary checklist

Before pushing a new branch, confirm:

- [ ] Base is the current protected trunk, fetched fresh.
- [ ] Name matches `<type>/[<scope>/]<slug>[-<issue>]` in kebab-case.
- [ ] Scope segment present only when the repo has multiple apps and the slug is ambiguous.
- [ ] One concern per branch; branch expected to merge within days.
- [ ] `git check-ref-format --branch <name>` passes.
- [ ] Branch is not `main`, `develop`, or a `release/*` branch.
