---
description: "Use when writing or editing unit tests, domain tests, application tests, test helpers, or test assertions"
applyTo: "tests/**"
---

# Testing Patterns

Use this file as the more specific rule for files under tests/**. When a test file or test helper is being edited, follow these instructions ahead of broader developer guidance, especially for event-sourced aggregates, handlers, and boundary-layer tests.

Keep tests fast, isolated, repeatable, self-checking, and small. These rules align with current .NET unit-testing best practices and the repo's architecture guidance.

## Naming

- All test methods: `Given_<context>_When_<action>_Then_<outcome>`.
- Command-handler tests should still use `HandleAsync` in the action segment, for example `Given_<context>_When_HandleAsyncFor<UseCase>_Then_<outcome>`.
- Prefer a consistent, readable order for test methods within a file; alphabetical ordering is optional when it improves scanability, but do not reorder existing tests purely to satisfy this guideline.
- Use `[Fact]` for single scenarios, `[Theory]` with `[InlineData]` / `[MemberData]` for parameterised.

## Structure

Arrange/Act/Assert with blank-line separation:

```csharp
// Arrange
var aggregateId = new OrderId(Guid.NewGuid());
OrderAggregate aggregate = CreateDraftOrder(aggregateId);

// Act
Result<IEnumerable<object>, DomainError> result = aggregate.HandleRename("New Name");

// Assert
result.IsSuccess.ShouldBeTrue();
```

- One behavior per test.
- Prefer one Act step per test. If only inputs vary, use `[Theory]`. For lifecycle or state-machine scenarios, a small multi-step sequence is acceptable when the full transition is the behavior under test.
- Use the smallest setup and input that proves the behavior.
- Prefer helper methods/builders over hidden shared setup.

## Assertions (Shouldly)

- Guard result, maybe, and nullable values before dereferencing: assert success or has-value first, then assert the payload is not null before inspecting it, for example `result.IsSuccess.ShouldBeTrue(); result.Value.ShouldNotBeNull();` or `maybeValue.HasValue.ShouldBeTrue(); maybeValue.Value.ShouldNotBeNull();`.
- `result.IsSuccess.ShouldBeTrue()` — never call `.Value` without first asserting success.
- `maybeValue.HasValue.ShouldBeTrue()` / `maybeValue.HasNoValue.ShouldBeTrue()` — prefer these over nullable assertions for optional business values.
- `events.ShouldHaveSingleItem()`, `event.ShouldBeOfType<OrderCreated>()`.
- `result.Error.Code.ShouldBe(DomainError.Codes.OrderArchived)`.
- Prefer asserting observable outcomes, returned events, DTOs, and state over implementation details.
- Do not read product source files such as `src/**/*.cs`, `src/**/*.razor`, or implementation `.js` files merely to assert source snippets. Prefer behavior through public APIs, rendered output, HTTP responses, serialized results, or dedicated analyzer or scanner tests for repo-wide banned patterns. Keep file-content assertions for shipped artifacts and policy surfaces such as workflows, manifests, scripts, docs, snapshots, or analyzer and scanner fixtures.
- Prefer behavior-based assertions over tests that lock behavior to incidental source text.

## Entry-point and bootstrapping types

- Do not use reflection-based lookups such as `Assembly.GetType("Program", throwOnError: false)`, `GetEntryAssembly()`, or similar mechanisms to resolve API or host entry-point types in tests.
- Prefer direct references to the concrete entry-point type, such as `typeof(Program)`, and use the existing `InternalsVisibleTo` access rather than reflection-based bootstrapping.
- If a test needs to exercise bootstrapping behavior, target the explicit entry-point type directly and keep the test focused on observable behavior.

## Configuration-file Tests

- When testing configuration files such as JSON, YAML, TOML, XML, launch manifests, task manifests, workflow files, or devcontainer manifests, keep assertions structural.
- Assert that required keys or sections exist and are non-null.
- Assert that a configured command points to the correct script or entry point, for example `run-lifecycle-stage.sh` or another checked-in script path.
- If you need fuller structure coverage, prefer schema or shape validation over string-fragment assertions.
- Do not assert on warning text, embedded log messages, exact CLI flags, flag ordering, or other command internals inside config values.
- Do not use `ShouldContain` or `ShouldNotContain` to lock down incidental command wording in config strings.
- Only use `ShouldNotContain` in a config-file test when it protects against a specific known security or incident regression, and add a short comment explaining that regression.
- If command behavior matters, test the underlying script or tool directly instead of the config string that invokes it.

## Mocking (NSubstitute)

- Prefer real values and reusable fakes over mocks.
- Mock only secondary ports defined in Application (for example an external-service adapter port or an event-store port such as `IEventStore<T>`).
- Never mock domain objects or event-store internals.
- Setup: `_eventStore.LoadAsync(id, Arg.Any<CancellationToken>()).Returns(Maybe<T>.From(aggregate));`.
- If a test needs many mocks or a lot of setup, treat that as a design smell. Reconsider the seam, split responsibilities, or introduce a fake.
- Verify only important side effects on outbound ports; do not mirror every internal call.
- In event-sourced and boundary-layer tests, behavior can legitimately include emitted domain events, staged integration events, HTTP outcomes, outbox or idempotency writes, and dispatch through approved outbound ports when those are the contract of the handler, endpoint, or consumer under test.

## Domain Tests

- Call `Handle()` directly on the aggregate — assert returned domain events.
- Build aggregate state with private helpers that apply events directly.
- Test behavior through public methods, not private implementation details.
- When arranging optional state, prefer `Maybe.From(value)` and `Maybe.None<T>()` over raw nullable reference assignments.

## Rules

- Each test creates its own test IDs (tenant, aggregate, or other identities) with fresh GUIDs; do not share identity state between tests.
- Use the repo's shared test helpers (for example under `tests/shared/`, where provided) — never duplicate setup logic.
- No `Thread.Sleep` or fixed delays — use polling helpers.
- Avoid loops, conditionals, or other logic in tests when a `[Theory]` or helper makes the intent clearer.
- Avoid one-letter local identifiers in tests. Use names like `event`, `command`, `template`, `node`, `index`, or another role-based name that explains intent.
- Do not use acronym-based local identifiers like `sut`, `agg`, `evt`, `cmd`, or `ctx`; name the variable after its actual role, such as `aggregate`, `handler`, `event`, `command`, `state`, or `context`.

## Browser Route Verification

- When a change affects user-visible UI and can be exercised locally, do not stop at unit tests alone. Run the lightest browser proof that can show the behavior: the internal VS Code browser for quick smoke checks, Playwright tooling for richer multi-step verification, and checked-in Playwright tests for stable regressions.
- For exploratory browser debugging in the web UI project, prefer the internal VS Code browser or the workspace Playwright MCP server before expanding checked-in Playwright for .NET coverage.
- Use the repo's deterministic Playwright-friendly routes and test-authentication entry points (where provided) for auth-shell, authorization, access-denied, and not-found scenarios instead of real SSO when the identity backend is not the thing under test.
- Keep checked-in browser tests (for example under `tests/browser/`, where provided) focused on stable, high-value regressions. Use MCP for one-off diagnosis, console or network inspection, and prompt-driven UI triage.
