---
name: dotnet-test
description: ".NET test authoring and execution. Use when: adding or updating unit, integration, UI, or browser tests for aggregates, handlers, or web flows."
---

# .NET test skill — verification

Use this when you need to add or run .NET tests for the repository. Follow [.kilo/rules/instructions/testing.instructions.md](../../rules/instructions/testing.instructions.md) first. Treat this skill as a workflow aid for test authoring and execution; it does not override the more specific file-scoped guidance in [.kilo/rules/instructions/testing.instructions.md](../../rules/instructions/testing.instructions.md) for files under tests/**.

## Default approach

- Write tests in the repo's `Given_<context>_When_<action>_Then_<outcome>` style.
- Prefer small, isolated tests with real values and fakes only at the application-port boundary.
- Keep assertions focused on observable outcomes, returned events, DTOs, HTTP responses, or rendered behavior.

## Guardrails

- For event-sourced aggregates and handlers, test the behavior through the aggregate or handler API rather than implementation details.
- Follow the canonical testing rule in [testing.instructions.md](../../rules/instructions/testing.instructions.md): prefer behavior-based assertions over tests that lock behavior to incidental source text.
- For event-sourced handlers and boundary-layer code, behavior may include appended domain events, staged integration events, HTTP results, outbox or idempotency persistence, and dispatch through approved outbound ports when those effects are the contract under test.
- Use the repo's shared testing helpers (for example under `tests/shared/`, where provided) and keep test identity creation (tenant, aggregate, or other test IDs) local to each test.
- For UI changes, do not stop at unit tests alone; add or run the lightest browser proof available, such as the internal VS Code browser or the repo's Playwright browser tests (for example under `tests/browser/`, where provided).

## Verify

- Run targeted commands such as `dotnet test <project> --filter <name>` from a host checkout, dev container, or Codespace — no container-specific environment is required — then use the repo's runtime or troubleshooting guidance if the failing surface is runtime-related.
