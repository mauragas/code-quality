---
description: "Address unresolved PR review comments. Use when fixing active pull request feedback, assessing whether comments are valid, or reading unresolved threads through the GitHub pull request integration."
agent: reviewer
---

# Address PR Comments

Work on the pull request or review feedback described in the user's additional text. Load and follow the `address-pr-comments` skill for the triage pattern.

Keep the VS Code GitHub Pull Requests extension workflow as the default path when running in VS Code with that extension available; in Kilo CLI (or any session without the extension tools) use the `gh` fallback from the skill so the workflow still completes. The `tool_search/tool_search_tool` and `github-pull-request_*` tools are VS Code Copilot deferred tools, not Kilo tools, so never mandate them outside VS Code Copilot sessions.

Preferred flow:

- If no PR number is provided but an active pull request is available, use that.
- If a PR URL or number is provided, load or refresh that pull request through the VS Code GitHub Pull Requests extension when in VS Code; in Kilo CLI, read metadata with `gh pr view <number>` and review threads via the skill's GraphQL fallback.
- When GitHub PR tools are deferred in a VS Code Copilot session, call `tool_search/tool_search_tool`, then use `github-pull-request_currentActivePullRequest` with `refresh=true` to inspect the active PR.
- If the active PR state is missing or stale in VS Code, refresh it and re-run the extension tools; use the `gh` REST/GraphQL fallback for triage and resolution when extension state is unavailable or the session is Kilo CLI.
- Do not use token-based auth flows outside `gh`'s own authenticated session, local helper scripts, session-store guesses, or ad-hoc payload hunting as substitutes for the extension workflow or the `gh` fallback.
- Before changing code, determine the authoritative change scope from local git history on the checked-out branch compared with the local base branch. Prefer the PR base branch when known; `main` is the usual default. Do not fetch or pull from GitHub just to compute that diff. If the local base branch is missing or may be stale, or the workspace is not on the PR branch tip or has unrelated dirty changes, call that out explicitly.
- Before changing code, assess each review comment against the current code and classify it as one of: valid and actionable, already addressed and safe to skip, flawed or questionable, or needing human or product follow-up. Do not apply changes blindly just because a thread is unresolved.
- Group comments into the smallest safe implementation batches. Keep fixes minimal and scoped to the review feedback unless a tiny adjacent cleanup clearly improves the touched code.
- Follow `AGENTS.md`, the repo's `.kilo/` instructions, and relevant skills (e.g. `clean-architecture-check` for boundary feedback). Update `docs/`, `AGENTS.md`, or `.kilo/` customizations when the feedback changes them.
- Validate each batch with the narrowest useful test before moving to the next comment, and finish with the repo's own format/build/test commands for the touched scope. If the review touches persistence, schema, bootstrapping, or host wiring, call out any remaining manual verification gap.
- Resolve a thread through the GitHub integration, the `gh api graphql` `resolveReviewThread` mutation, or the web UI only when the thread is genuinely satisfied and the fix or safe-skip rationale is verified. Do not resolve flawed or questionable comments blindly; call them out explicitly.
- After resolving one or more threads, refresh the active PR again and confirm the remaining unresolved-thread count. If the request is to resolve all comments, finish only when the refreshed PR view shows zero unresolved threads or the remaining blockers are stated clearly.
- If a resolved thread depends on a fix that is still only local and not yet committed or pushed, say that explicitly in the summary instead of implying the remote branch already contains the fix. Do not commit or push unless the user explicitly requests it.
- If both the VS Code extension workflow and the `gh` fallback still cannot continue because the active PR state is unavailable or `gh` is unauthenticated, say that limitation clearly in the summary.

At the end, summarize:

1. which threads or themes were fixed
2. which comments were valid but already addressed or safe to skip
3. which comments appear flawed, questionable, or still need a human answer or product decision
4. which threads still need manual follow-up or manual resolution in GitHub, if any
5. what tests, builds, or diagnostics were run and whether they all passed

## Input

User input / arguments: $ARGUMENTS
