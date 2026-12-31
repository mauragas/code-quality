---
description: "Use when optimizing C#/.NET performance, allocations, startup time, UI responsiveness, concurrency, or long-running async work. Covers hot-path evidence, collection/string costs, cancellation, and synchronization."
applyTo: "**/*.cs"
---

# .NET performance and concurrency instructions

- Start with a named hot path and a reproducible symptom. Prefer a focused test, benchmark, trace, or measurable before/after observation; do not trade readability for a speculative micro-optimization.
- Preserve correctness, data durability, stable ordering, and UI responsiveness. An allocation win is not acceptable if it changes revisions, ordering, persistence, cancellation, or event behavior.
- Inspect the analyzers the repo actually enables before proposing a manual rewrite; enabled CA/IDE/Roslynator/ Meziantou/Sonar rules under warnings-as-errors already cover many hot-path smells.
- Avoid repeated LINQ enumeration in services. Materialize once when a collection must be filtered or traversed multiple times; otherwise prefer the clearest single-pass query.
- Keep contract collections as `IReadOnlyList<T>`/`IReadOnlyDictionary<TKey,TValue>` and build mutable collections internally. Do not expose a mutable list from shared state or repository snapshots.
- Use direct `Count`, `Length`, `TryGetValue`, and `TryAdd` paths when they are clearer than LINQ or multi-step lookup. Use ordinal string comparers for ids and persisted keys.
- Use `StringBuilder` or framework formatting/parsing overloads only when the cost is real or the code becomes clearer. Keep `InvariantCulture`, `Ordinal`, and `OrdinalIgnoreCase` semantics unchanged when optimizing.
- Do not introduce `Span<T>`, `Memory<T>`, ref structs, pooling, `CollectionsMarshal`, or caching solely to reduce an unmeasured allocation. They are appropriate only when the hot path and ownership/lifetime model have been proven.
- Cache immutable process-wide lookup data only when invalidation is explicit. Do not cache user state that can change through repositories, settings, overlays, or ordering inputs.
- Keep I/O asynchronous. Never use `.Result`, `.Wait()`, `.GetAwaiter().GetResult()`, or `Task.Run` as a replacement for asynchronous repository, file, or HTTP APIs.
- Pass `CancellationToken` through long-running or user-cancelable work and place it last in the method signature. Observe cancellation; do not translate `OperationCanceledException` into success or silently continue after cancellation.
- Use `Task` for normal asynchronous operations. Use `ValueTask` only for an API that genuinely benefits from frequent synchronous completion or already exposes `ValueTask`, such as browser interop wrappers. Do not hide an arbitrary `Task` behind a `ValueTask` without evidence.
- Preserve the UI synchronization context in components and state services unless the method is proven UI-independent. `ConfigureAwait(false)` in test infrastructure is not a blanket rule for UI code; follow the repo's configured posture.
- Serialize writes and re-entrant state mutations with narrow gates (e.g. `SemaphoreSlim`); never hold `lock` across an `await`. Release gates in `finally` and keep the protected section as small as possible.
- State services raise change events only after durable state is updated. Make notification and subscription behavior explicit, and avoid duplicate refreshes or overlapping writes that can regress revisions.
- Treat the UI thread as a latency budget: keep rendering projections and model mapping deterministic, avoid hidden repository work in render code, and use injected state services for mutations.
- For time-dependent behavior, prefer `TimeProvider` or an existing deterministic clock boundary over direct `DateTime.Now` / `DateTimeOffset.Now`, so tests can cover boundaries without sleeping.
- Validate with the smallest behavior-scoped test first, then the repo's format/build/test commands for the complete change.
