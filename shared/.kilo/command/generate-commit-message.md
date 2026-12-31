---
description: "Generate a copy-paste-ready commit message for staged changes from the current chat session model, bypassing the built-in SCM generate-commit-message 30-second timeout."
agent: developer
---

# Generate Commit Message

Generate a copy-paste-ready commit message in this chat session as a workaround for the built-in VS Code Source Control "Generate Commit Message" button, whose backend timeout is hardcoded at 30 seconds (35 seconds client-side) and which uses the slow `small_model`, so it times out on large diffs or large/local-model setups.

This command runs with the current session model and therefore has no 30-second limit. Never call the built-in commit-message API, and never use `small_model`.

## Scope from `$ARGUMENTS`

- Empty arguments (default): staged changes only, via `git diff --staged` (equivalently `git diff --cached`), matching the built-in button behaviour.
- `unstaged`: unstaged tracked changes only, via `git diff`.
- `all`: staged plus unstaged tracked changes; untracked files are named only and are not diffed.

## Step 1: Establish the in-scope diff

- Run `git status --short` and `git diff --staged --stat` (or the `git diff --stat` / combined equivalent for `unstaged` / `all`) to establish what is in scope.
- If nothing is in scope, stop and explicitly say there is no staged diff to describe (or, for `unstaged` / `all`, no in-scope diff to describe), and tell the user to stage files first, for example with `git add <files>`.
- If staged and unstaged edits coexist in the same file, use only the in-scope hunks and ignore the rest.

## Step 2: Derive the message style from repo policy and recent history

- Follow the repo's declared commit policy first (`AGENTS.md`, `.kilo/` instructions, or a `commit_message.prompt` in `kilo.jsonc` — a configured prompt overrides the defaults below). Conventional Commits (`feat(core): …`, `fix(ui): …`, `docs: …`) is the usual policy shape; scopes name the touched area — derive scope vocabulary from the repo structure and recent history instead of assuming a fixed list.
- Run `git log --oneline -20` to confirm the dominant recent wording and scope vocabulary. Where history and declared policy disagree, policy wins; where no policy is declared, match the dominant history style (e.g. plain imperative subjects from squash merges).
- Do not invent or copy a `(#nn)` PR number into the generated subject.

## Step 3: Read the diff

- Small diff: read the full in-scope diff, for example `git diff --staged` for the default scope.
- Large diff (many files or thousands of lines): do not dump the whole diff blindly; inspect `git diff --staged --name-status` (or the equivalent for the chosen scope) and per-area diffs such as `git diff --staged -- <path>`, grouped by directory or concern, summarise the intent per group, then compose one message for the whole in-scope set.

## Composition rules

- Subject: maximum 72 characters, imperative mood, no trailing period, describing intent and why rather than listing files.
- Add no `Co-Authored-By:` trailer unless repo policy explicitly requires trailers.
- Invent no issue or PR numbers.
- Never reproduce a secret or token found in the diff; warn instead if one is present.
- Never propose committing git-ignored or external content (generated output, private data checkouts); if it appears in scope, warn that it must not be committed from this repository.
- Add body bullets only when the change is complex or multi-area, explaining what changed and why in short bullets wrapped at 72 characters in the output message.
- If the in-scope changes mix clearly unrelated concerns, still give one primary message for the whole set first, then a short optional split suggestion with a group and a subject per group (one logical change per commit).
- If the user asks for a different or regenerated message, or passes a previous message, produce a materially different framing (a different verb, scope, or angle), not a rewording of the same subject.

## Hard limits

This command is read-only. Never run `git add`, `git commit`, `git amend`, or `git push`, never edit files, and never stage anything.

## Output contract

Output the commit message first, as a copy-paste-ready fenced/text block containing the subject, a blank line, and any optional body bullets, with no preamble before the message block. Follow it only with brief separate notes if needed, such as the scope covered, an optional split suggestion, or a secret/external-content warning.

## Input

User input / arguments: $ARGUMENTS
