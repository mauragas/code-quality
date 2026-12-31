---
description: "Use when writing or reviewing C# — models, services, repositories, async code, nullability, outcomes, and analyzer compliance."
applyTo: "**/*.cs"
---

# C# instructions

- Target the repo's configured TFM. Nullable reference types enabled; treat warnings as errors (set in `Directory.Build.props` or equivalent).
- Fix diagnostics in touched C# files before considering the task done; do not leave compiler, analyzer, or nullability warnings unresolved without a specific reason.
- `sealed` on classes unless inheritance is deliberate; `static` on helpers that touch no instance state.
- File-scoped namespaces; `using` directives outside the namespace, sorted, System first.
- Private fields `_camelCase`; locals `camelCase`; members/types PascalCase; interfaces `I`-prefixed.
- Prefer `record` / `readonly record struct` for immutable value-like models and contracts; use classes for services with behavior or where frameworks require mutable reference types.
- Prefer non-nullable reference and value types by default. Use `?` only when absence is a real, modeled part of the contract or is required by framework/external boundaries.
- Do not use `null` as a general-purpose control-flow signal. Prefer `Maybe<T>`, `Result<T>`, empty collections, `Try*` patterns, or equivalent explicit outcome models.
- Method parameters in core, service, and repository code should be validated, non-nullable inputs. Convert nullable, optional, or weak external data into `Maybe<T>`, validated value objects, or `Result<T>` before invoking deeper methods.
- Nullable input parameters on methods or constructors we own need a specific reason: genuine modeled absence or an unavoidable framework/external boundary. If `null` would only mean "use defaults", "leave unchanged", "current item", "skip this branch", or "no entries", replace it with an overload, separate method, empty collection, default object, or a dedicated value/options type.
- Apply the same discipline to properties we own: properties should be non-nullable by default. If a property only uses `null` to mean "empty", "not loaded yet", "no message", "no error", or "nothing selected", replace it with an empty collection, empty string, explicit boolean, default object, or a dedicated state model. Keep nullable properties only when absence is a real, modeled part of the contract or is required by a framework/external boundary.
- Apply the same rule to `out` parameters we own: do not use `out T?` just to signal failure, missing data, or "not found" when the method already returns a `bool`/outcome. Keep `out` values non-nullable with a neutral default on the failure path, or prefer an explicit `Result<T>` / `*Outcome` model instead of `out` altogether.
- Apply the same rule to return values: do not use nullable returns on methods we own when `null` only means "empty", "no message", "not loaded", "skip this item", or another expected branch. Prefer empty strings/collections, `Try*` methods, `Result<T>` / `Maybe<T>`, or a dedicated outcome/value type so callers do not have to infer ordinary control flow from `null`.
- Normalize nullability at the edge: validate constructor arguments, mapped DTOs, configuration, storage reads, and UI input before values enter core services or domain models.
- Use `ArgumentNullException.ThrowIfNull` (where repo policy allows it), targeted guard clauses, and `nameof(...)` at public and domain boundaries so failures are immediate and precise.
- Avoid the null-forgiving operator (`!`) unless the code has already proved non-nullability and a framework API cannot express it; leave a short comment when the proof is not obvious.
- Keep methods small and single-purpose. Split orchestration, validation, persistence, and mapping into separate collaborators instead of growing multi-responsibility methods.
- Define ports in inner-layer projects and implement adapters in outer-layer projects. Do not put storage, HTTP, browser, file-system, or UI concerns into inner-layer services or models.
- Prefer constructor injection and narrow interfaces over service locators, ambient state, or reaching into unrelated services.
- Keep mapping at adapter boundaries: convert DTOs, storage shapes, JSON/YAML payloads, and JS data into validated domain inputs before calling inner-layer services.
- Avoid boolean flag parameters that switch behavior inside a method. Prefer separate methods, option objects, or strategy abstractions with intention-revealing names.
- Treat external APIs, storage, file I/O, parsing, JS interop, and HTTP as untrusted borders: catch exceptions there, then translate them into `Result<T>`, domain-safe errors, or user-safe state instead of letting raw exceptions propagate through the app.
- Async all the way for I/O and persistence: never block on tasks with `.Result`, `.Wait()`, or `.GetAwaiter().GetResult()`, and flow `CancellationToken` through cancellable or long-running APIs (see also the `dotnet-performance` instruction). If the repo's no-throw policy bans a helper generically, the policy allowlist governs.
- Prefer `using` / `await using` with obvious ownership for `IDisposable` / `IAsyncDisposable` dependencies; do not hide disposal responsibility.
- Avoid nested ternary operators (SonarLint S3358). When a conditional chain has more than one branch, prefer a `switch` expression over if/else chains — this satisfies S3358 and IDE0045/IDE0046 ("if statement can be simplified") when those analyzers are enabled. Keep any single (non-nested) ternary to genuinely two-way choices.
- Guard invariants early with clear argument validation and domain checks; fail fast before invalid state crosses the boundary into trusted code.
- Throw exceptions for programmer errors, broken invariants, or truly impossible states inside trusted code; do not use exceptions for expected business outcomes or recoverable border failures.
- Do not use exceptions as alternate return values or branch-selection signals. If callers are expected to react differently to validation rejection, revision conflicts, user cancellation, not-found, unavailable storage, or other ordinary outcomes, model that flow with `Result<T>`, `Maybe<T>`, `Try*`, or a domain-specific `*Outcome`/`*Result` type instead of `throw`/`catch`.
- Do not introduce custom `*Exception` types for optimistic concurrency conflicts, validation problems, import warnings, or other user-correctable outcomes just so another layer can catch them, inspect the type/message, and continue.
- Repositories, clients, and state services must not translate expected branches by catching one custom exception type and rethrowing another. Return an explicit outcome once, then switch on that outcome through normal control flow.
- Use `DateOnly`/`TimeOnly` over `DateTime` for calendar values; ISO-8601 strings ("O" round-trip) cross persistence or import/export boundaries.
- Use `StringComparison.Ordinal` or `OrdinalIgnoreCase` for identifiers, slugs, file paths, and persisted data keys; use culture-aware comparisons only for user-visible text.
- Parse and format persisted or imported numeric/date/text data with `CultureInfo.InvariantCulture` unless the feature is explicitly user-locale-driven.
- Collections in contracts are `IReadOnlyList`/`IReadOnlyDictionary`; construct with `List<>`/`Dictionary<>` internally.
- Prefer LINQ when it clarifies intent, but avoid repeated enumeration or allocation-heavy query chains in hot paths; materialize once when multiple passes are needed.
- Analyzer prompts (CA/IDE/Sonar) are treated as errors: fix the cause, silence only with a justified inline `#pragma` or `.editorconfig` exception, never with blanket `NoWarn`.
- Prefer pattern matching (`is`, `switch` expressions) over type-casting chains.
- Derived file names mirror their main file (`X.cs` → `XTests.cs` in the test project).
