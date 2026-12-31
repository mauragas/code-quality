---
name: troubleshooting
description: >-
  Cross-layer troubleshooting workflow: reproduce small,
  capture evidence, narrow the failing layer, then fix. Use
  when isolating a root cause in code, runtime, browser,
  tooling, or local environment, or choosing the lightest
  browser proof surface for a UI change.
---

# Troubleshooting — diagnose before fixing

A good outcome names the failing layer, the evidence, and the next smallest credible action. Diagnose first; only then hand off to implementation.

## Start with the lightest useful tool

1. Read the relevant code, config, and adjacent patterns (nearest service + neighboring test).
2. Reproduce with the smallest reliable surface: one filtered test, one project build, one endpoint, one page.
3. Capture evidence: terminal output, test failure text, browser state, HTTP status/body, logs, or DB state.
4. Narrow the failing layer using the map below — build the map from the target repo's structure; do not import a specific repo's project names. Example rows:

| Layer                  | First probe                                                              | Escalate to                                                            |
| ---------------------- | ------------------------------------------------------------------------ | ---------------------------------------------------------------------- |
| Domain/core logic      | Filtered unit test                                                       | Fix with failing test first                                            |
| UI components/state    | Component test, then browser                                             | Browser skill below                                                    |
| Persistence/migrations | Migration/fixture test; inspect DB state                                 | Migration procedure, never reseed over a present DB as a first resort  |
| Browser-local state    | Fresh vs seeded profile state                                            | Browser skill below                                                    |
| HTTP/backend boundary  | Endpoint status/body; health endpoint                                    | Backend owner surface                                                  |
| Runtime/orchestration  | Health endpoints, logs, resource status                                  | Run recipe in repo docs                                                |
| Build/format/toolchain | Narrow build; `dotnet --version`/workload list; task/launch config names | Fix named task/config; do not blame app code until toolchain is proven |

**Hand off only after the layer is proven.** For a regression, fix test-first with a single hypothesis; re-run the repro plus the narrowest suite after the fix.

## Browser surfaces (lightest first)

Pick by what the repo actually configures — verify, never assume a surface exists:

| Surface                                   | Best for                                                                   | Verify first                                          |
| ----------------------------------------- | -------------------------------------------------------------------------- | ----------------------------------------------------- |
| Built-in `#browser` / Integrated Browser  | Quick navigation, content reads, screenshots, simple smoke checks          | `kilo-browser-automation` skill setup                 |
| Workspace Playwright MCP (`playwright/*`) | Iterative diagnosis, structured snapshots, multi-step flows                | `.vscode/mcp.json` present and server enabled/trusted |
| Playwright CLI (`playwright-cli`)         | Token-efficient repeated commands, headed runs, console/network inspection | CLI installed; else fall back to the two above        |
| Checked-in Playwright tests               | Repeatable regression flows in CI                                          | Project suite exists                                  |

When a UI-affecting change can be exercised locally, finish with the lightest browser proof that shows the new behavior in the live panel — never stop at code inspection or logs.

## Runtime surfaces

- **Aspire repos:** `aspire ps`/`aspire describe` for resources and health, `aspire logs` / `aspire otel logs` / `aspire otel traces` for evidence, `aspire doctor` for environment problems. Confirm which entry point the user actually started (orchestration vs focused watch/hot-reload task) before expecting rebuild behavior.
- **Non-Aspire repos:** run hosts directly per repo docs; verify health endpoints before blaming business logic.
- **Hosts:** reuse a healthy already-running instance on the canonical port; if its state is stale, stop it before starting fresh — never debug a second host bound to the same port.
- A 503/401 from a fail-closed backend is usually configuration (no auth/sync key configured), not a code bug. Check config before code.

## MCP troubleshooting checklist

1. Inspect `.vscode/mcp.json` (workspace) or user settings.
2. Confirm the server is enabled and trusted.
3. Check workspace- vs user-scoped registration.
4. Read VS Code MCP output / chat troubleshooting logs.
5. Verify settings/arguments against current official docs before changing them. Do not assume optional MCP capabilities are enabled until confirmed.

## Verify the diagnosis

State the layer, the evidence (command/output/state observed), and the smallest next action. After any fix, rerun the repro that showed the failure plus the narrowest relevant test suite; persistence/host fixes additionally need a browser or device pass when the repo has one.
