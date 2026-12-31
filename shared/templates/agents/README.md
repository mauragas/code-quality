# Agent templates

Nine generalized Kilo specialist agent templates (`mode: all`), distilled from two repos' customized sets — `architect`, `debugger`, `developer`, `planner`, `researcher`, `reviewer`, `tester`, `troubleshooter`, `writer` — with every repo-specific fact stripped: project and solution names, ports, paths, stack specifics (Marten, SQLite, MAUI/Android entry names), and one repo's policy choices.

## Design choices baked in

- **Completion**: every template points at the `mandatory-completion` skill for the six-step standard instead of inlining a repo-local copy, adapted per role.
- **Handoff**: name the next specialist in output by default; direct invocation (Task tool with explicit `subagent_type` from the repo's approved list) only where the repo's routing docs define that mechanism. Never default selection, never a model name as identifier.
- **PR tooling**: follow the consuming repo's stated policy; the template default is the VS Code GitHub Pull Requests extension in VS Code and the `gh` GraphQL fallback in Kilo CLI (see the `address-pr-comments` skill). Repos that mandate extension-only override in their `AGENTS.md`/instructions.
- **Repo facts are referenced, not restated**: build/test commands, runtime entry points, ports, and surface skills are named generically ("the repo's documented commands", "the surface skill this repo defines") so a template is usable unmodified in any repo, including as a global agent.

## Instantiating in a repo

1. Copy the needed files to `.kilo/agent/<role>.md`.
2. Adjust only where the repo genuinely differs: description triggers, instruction/skill pointers for repo-specific surfaces, tool bounds, and any repo-mandated policy (PR tooling, delegation mechanism).
3. Add the role names to the repo's approved-specialist allow-list (its `AGENTS.md` surface table and routing index), and point persona instructions at the templates' role sections instead of duplicating them.
4. Validate with the repo's agent-surface validator if it has one; format Markdown with the synced `format-md.py`.

Templates are one-time copies (like `.editorconfig`), not synced assets: instantiations are owned by the consuming repo afterward. Improvements to the general shape go back into the templates here, not into one repo's copy alone.
