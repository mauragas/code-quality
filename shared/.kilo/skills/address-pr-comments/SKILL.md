---
name: address-pr-comments
description: >-
  Triage, classify, and address pull request review feedback
  with a minimal, evidence-backed fix and narrow verification.
  Use when a PR has review comments or unresolved threads that
  need action, in VS Code (GitHub Pull Requests extension) or
  Kilo CLI (gh fallback).
---

# Address PR comments

Use when a pull request has review feedback that needs action, not just acknowledgement.

## Working pattern

1. Inspect the active PR, or the PR URL/number provided.
2. Pick the tooling path that matches the session:
   - **VS Code with the GitHub Pull Requests extension:**
     the extension workflow is the default. The
     `tool_search/tool_search_tool` and `github-pull-request_*`
     tools are VS Code Copilot deferred tools — use them only
     in Copilot sessions (`github-pull-request_currentActivePullRequest`
     with `refresh=true` to inspect the active PR).
   - **Kilo CLI (or extension state unavailable):** use the
     `gh` fallback — `gh pr view <number>` for metadata and
     the GraphQL snippets below for threads/resolution.
   - If active-PR state looks stale in VS Code, refresh the
     PR and re-run the extension tools.
3. Determine authoritative scope from the local branch diff against the local base branch (`git diff <base>...HEAD`, usually `main`) before editing. Do not fetch or pull just to compute that diff; if the local base may be stale or the workspace is not on the PR tip, call that out.
4. Classify every comment before touching code:
   - valid and actionable
   - already addressed and safe to skip
   - flawed or questionable
   - needing human or product follow-up
5. Fix only actionable items, in the smallest safe batches, each kept in its owning layer. A comment can be valid even when it points at a doc/instruction/skill file — fix that surface directly instead of broadening into code.
6. Verify each batch with the narrowest relevant test, build, format, or diagnostics step for the touched scope; broaden only when the comment clearly expands the risk.
7. Resolve only genuinely satisfied threads — via `resolveReviewThread` (extension/UI) or the `gh` mutation below. Never resolve flawed comments blindly.
8. Refresh the PR and confirm the unresolved-thread count moved as expected; for "resolve all", confirm zero unresolved before declaring completion.
9. Summarize: fixed, already addressed, flawed/follow-up, verification run and result, and whether any resolving fix is still only local. Do not commit or push unless asked.

## gh fallback snippets (Kilo CLI)

List review threads:

```bash
gh api graphql -f query='query($owner:String!,$name:String!,$number:Int!){repository(owner:$owner,name:$name){pullRequest(number:$number){reviewThreads(first:100){nodes{id isResolved comments(first:20){nodes{author{login} body path line}}}}}}}' -f owner=<owner> -f name=<repo> -F number=<PR>
```

Resolve a satisfied thread:

```bash
gh api graphql -f query='mutation($threadId:ID!){resolveReviewThread(input:{threadId:$threadId}){thread{id isResolved}}}' -f threadId='<thread-id>'
```

## Guardrails

- Do not use token-based auth flows outside `gh`'s own session, local helper scripts, session-store/workspace storage searches, or ad-hoc payload hunting as substitutes for either path above.
- If both paths fail (no extension state, `gh` unauthenticated), report the limitation explicitly instead of improvising around it.
- Keep changes scoped to the comment; no unrelated refactors while addressing review feedback.
