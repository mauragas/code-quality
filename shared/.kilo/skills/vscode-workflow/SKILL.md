---
name: vscode-workflow
description: >-
  Work correctly inside VS Code with Kilo/OpenCode agents — what editor
  state is and is not visible (Problems panel, unsaved buffers,
  selection, terminal, open tabs), how to reproduce diagnostics with
  CLI checks, how to use @-mentions, Code Actions, and MCP/LM-Tool
  bridges, and how to avoid disturbing the user's live editor
  session. Use whenever a task runs in VS Code, mentions
  Problems/diagnostics/open tabs/selection/terminal output, or asks
  what the agent can see in the editor. Also use for always-run
  markdown lint and SonarQube/SonarLint check-and-resolve work.
---

# Working inside VS Code with Kilo / OpenCode agents

## First principle: the agent is not the editor

- Kilo's agent loop runs outside the extension host. It sees only the editor context Kilo explicitly bridges — never assume UI state.
- `opencode` in the integrated terminal is an external process. Its official VS Code extension is only a launcher (split terminal, selection/tab sharing, `@file#Lx-Ly` shortcuts), not an API bridge.
- GitHub Copilot is the exception: it is first-party core code with internal APIs (`#read/problems`, terminal detection). Do not assume its capabilities exist in Kilo/OpenCode.
- When asked "can you see X in VS Code?", answer from the table below. Never claim access that was not actually provided in the session.

## What is visible — and what is not

Visible (Kilo extension): focused file and open-tab list automatically; `@file` contents, `@terminal` sidebar output, `@git-changes`, past chats on mention only.

Visible (OpenCode CLI in terminal): workspace files on disk, its own shell; selection/tab only when shared via the launcher shortcuts.

Not visible (all): the Problems list (no `@problems` in current Kilo), unsaved buffer contents, current selection (unless explicitly shared), other terminals' output, debug state, editor commands/symbols (`vscode.execute*Provider`), or Copilot/Chat UI state.

## Diagnostics workflow (Problems panel replacement)

1. Ask the user to **save all files first** — tools read disk, and a dirty buffer is not what the agent sees.
2. Identify the project's own checks from its README/scripts (typecheck, lint, build, test — e.g. `tsc --noEmit`, `meson compile`/`ninja`). Never assume another project's commands.
3. Run the CLI equivalent. Expect possible drift from the editor: TS-server version, per-editor settings, files outside the CLI's include set, extension-only linters.
4. If an editor-only problem remains, have the user paste the Problems entry, or hover the problem and use the lightbulb → "Fix/Explain with Kilo Code" Code Action. Do not guess at unseen diagnostics.
5. Re-run the CLI checks after edits and **resolve all warnings and errors** they report — warnings are failures, not noise. Fix the root cause; do not silence checks or add suppressions. A warning/error proven pre-existing and unrelated (verified on unmodified code) is reported explicitly, never claimed as clean.

## Markdown and Sonar checks — always, not optional

- **Markdown:** whenever a task creates or edits Markdown (or docs are otherwise in scope), run Markdown lint over every touched `.md` file — the repo's `.markdownlint*` config when present, otherwise the `markdownlint` defaults plus `.editorconfig` basics (LF, final newline, indent). Resolve **all** findings before finishing, including MD013 line-length (rewrap, or use reference-style links for long URLs; do not disable the rule to make output look clean). If no linter/config exists, state in the report that the check was manual-only — do not claim lint-clean.
- **SonarQube/SonarLint:** whenever Sonar is configured for the project (`sonar-project.properties`, a CI Sonar job, SonarLint connected mode, or a reachable server/export), always fetch the current issues for the touched scope — server API (`GET /api/issues/search?componentKeys=<project>&resolved=false`, token from the environment only), a UI export, or CI/scanner results — and resolve **all** findings in scope, highest severity first, then re-fetch/re-run to prove clean. Never claim "Sonar-clean" from the editor Problems panel alone or without server data. If Sonar is not configured, state that explicitly; do not invent a scanner run or imply coverage. Manual review for smells/security issues complements Sonar — hotspots, duplication, and coverage need scanner-plus-server analysis.
- Both checks fold into the zero-warnings gate: a task is not done while markdown-lint or Sonar findings in the touched scope remain unresolved (proven pre-existing exceptions reported explicitly).

## Working safely against a live editor

- Disk is the source of truth for tools; check `git status`/`git diff` before editing and preserve the user's uncommitted changes.
- Never close, reorder, or revert editor tabs/buffers, and never send synthetic keys/clicks into the live desktop session (focus races close tabs and corrupt files). GUI automation belongs in an isolated Xvfb sandbox (see the `manual-gui-testing` skill where present).
- Never use `git stash` across Agent Manager worktrees — stash is shared. Resolve conflicts inside the worktree instead.
- Run shell commands with an explicit working directory; derive ports, caches, and databases per-worktree (`WORKTREE_PATH`/branch).

## When real editor APIs are actually needed

- **Own agent (Kilo/OpenCode CLI):** a small companion VS Code extension in the host exposing e.g. `vscode.languages.getDiagnostics()` over MCP (`mcp` section of `kilo.json`). Same bridge works for both CLIs; Kilo's `@terminal` already follows this pattern.
- **Inside Copilot Chat:** contribute a Language Model Tool (`vscode.lm.registerTool` + `contributes.languageModelTools`, finalized in VS Code 1.95). That reaches Copilot's harness, not Kilo's own.
- Proposed/internal VS Code APIs are not a dependency to plan around: they need `--enable-proposed-api` or core changes.

## Agent Manager / worktrees (when present)

- `.kilo/setup-script` (once, <5 min) and `.kilo/run-script` live in the main repo's `.kilo/`, not in generated worktrees or `kilo.json`.
- `.kilo/agent-manager.json` is diagnostic session state only — inspect selectively for lost sessions, never edit it to configure behavior.

## Verification and reporting

- Run the project's build/lint/typecheck/tests, markdown lint on touched docs, and Sonar checks where configured, with **zero warnings and zero errors** remaining; manually exercise user-facing changes (isolated GUI testing, not the live session).
- Review `git status`/`git diff`: only intended files, no build output.
- State plainly what was not verified: Problems-panel parity, unsaved buffers, live-session/Wayland-only behavior.
