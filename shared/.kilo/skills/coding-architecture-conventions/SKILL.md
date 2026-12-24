---
name: coding-architecture-conventions
description: "Repo-wide coding and architecture guardrails, including architecture boundaries, simplicity and readability (anti-overengineering) guardrails, verification expectations, runtime-proof habits, and implementation conventions."
---

# Coding and Architecture Conventions

Use this skill when implementing or reviewing changes that touch domain logic, application handlers, infrastructure adapters, UI components, tests, docs, or runtime wiring. It consolidates the repo's highest-value guardrails so the agent can make decisions that align with the repository's architecture and delivery expectations. Adapt the repository-specific names (policy file, routing prompts, browser tooling) to the consuming repo.

## When to Use

- Implementing or refactoring domain, application, infrastructure, or UI code
- Reviewing a change for architecture, quality, or verification gaps
- Choosing between multiple design options
- Deciding whether a change also needs docs, contract specs, roadmap, browser checks, or follow-up work

## Planning and Implementation Workflow

- When the change is broad or unclear, start with a compact plan before touching code: define the behavior change, the affected services or UI flow, the likely files or folders, the first proof step, and any docs or audit follow-up.
- When a plan already exists, start from that plan, load the matching file-scoped instruction from `.kilo/rules/instructions/`, and add one relevant skill only when it clearly helps.
- Use the repo's existing routing prompts or specialist agents for the next small cycle: a plan prompt for scoping, an implement prompt for execution, and the specialist prompts for docs, review, runtime, or browser follow-up.
- For implementation, prove the change first with a failing test, deterministic repro, build failure, or another targeted validation step; then make the smallest credible change and verify it.
- Finish with a short summary of the proof step, changed files, validation run, and any follow-up needed.

## Core Practices

### Documentation and verification

- Check official documentation before suggesting or applying APIs, CLI flags, package options, or framework patterns.
- Prefer repo evidence when it exists; if the repo does not confirm a behavior and official docs are unavailable, say so instead of guessing.
- For user-visible behavior, run the lightest practical live verification before finishing: an internal browser smoke test, a Playwright flow, or a targeted regression test.
- For runtime-affecting work, start with the repo's full-stack status and health checks before launching a new stack.
- When a change affects runnable behavior, use the repo's watch/host workflow rather than stopping at build-only evidence.

### Architecture guardrails

- Preserve Clean Architecture boundaries: Domain → Application → Infrastructure → Presentation.
- Keep event sourcing, transactional outbox, tenant isolation, and server-side authorization explicit.
- Keep multi-tenancy explicit and tenant-scoped in queries and writes.
- Prefer outbox-based integration events over ad-hoc side effects or direct service-to-service business calls.
- Keep the change small and durable; fix the root cause rather than layering workarounds.

### Implementation conventions

- Favor `async` / `await`, explicit types, records, and simple composition over clever or indirect constructs.
- Prefer `Maybe<T>` and functional error handling for optional values instead of propagating nulls through business logic.
- Avoid reflection, suppressed warnings, and unnecessary abstractions.
- Keep code DRY within the owning service boundary; do not create cross-service coupling for trivial reuse.
- Leave the surrounding code cleaner when you touch it.

### Simplicity and readability

Canonical rule: [AGENTS.md](../../../AGENTS.md) (§ Simplicity and readability) — complexity must earn its place, and new concepts pass the justification gate (current problem, simpler option rejected and why, ongoing cost). This section is the expanded catalogue agents and reviewers apply at the ladder's upper rungs.

Decision ladder — stop at the first rung that works: (1) do less — fix the root cause, delete dead/duplicated code, remove the branch or workaround; (2) reuse an existing pattern, helper, or type in the same service or adjacent code; (3) a small local change in the owning layer with direct, sequential code; (4) a new type, port, or value object only where a boundary or invariant genuinely requires it; (5) a new shared abstraction, project, service, dependency, or configuration surface only with a current second consumer.

| Anti-pattern                              | Smell                                                                                                                             | Simpler shape                                                                                                |
| ----------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------ |
| Premature abstraction                     | Interface, base class, or generic helper with one caller and no boundary to own                                                   | Inline it; extract on the second real caller or when duplication is proven                                   |
| Speculative generality                    | Options, flags, configuration, plugin/extension points, or generics for a future requirement not in approved scope or the roadmap | Build only the current case; record the future option instead of scaffolding it                              |
| Forwarding wrapper                        | Type or method whose body only delegates to one other thing, adding a name to learn                                               | Call the inner thing directly, or give the wrapper a real responsibility (translation, invariant, boundary)  |
| New layer / project / service for one use | Folder or project created around a single call site or feature                                                                    | Extend the owning layer in the existing service until a second consumer or a boundary justifies promotion    |
| Boolean flag parameters                   | `doX(bool flag)` branches that change meaning per caller                                                                          | Split into two explicitly named methods, or pass a small domain value object                                 |
| Clever or hidden control flow             | Long LINQ/functional chains, deep nesting, reflection/dynamic dispatch, inheritance used to hide ordering or side effects         | Sequential steps with guard clauses and named locals; break the chain at the step a reader must reason about |
| Branching around a broken path            | New `if` or workaround layered over code that should be deleted or fixed at the root                                              | Fix or delete the old path; keep one way the behaviour happens                                               |
| Premature optimisation / infrastructure   | Caching, queues, extra async boundaries, indexing, or pooling added without measured or clearly realistic evidence of a problem   | Prove the problem first (profile, realistic volume); optimise the measured hotspot only                      |
| Trivial-object machinery                  | Builder, factory, or options class for an object with one construction site and two fields                                        | A constructor, `Create` factory returning `Result`, or record — the shape the adjacent code already uses     |
| Gold-plated failure handling              | Defensive branches for states the type system, invariants, or callers already exclude                                             | Handle reachable failures; let unreachable states stay unreachable instead of modelling them                 |

Legitimate complexity is not the target: Clean Architecture boundary ports (Application `Ports/` implemented in Infrastructure), value objects guarding invariants, `Result`/`Maybe` at functional flows, projections, and outbox/integration events across services all earn their place because a boundary or invariant requires them. Name that boundary when adding one; the anti-patterns above are abstractions that own no boundary and serve no second caller.

Readability review questions — answer before finishing, and flag failing answers in review:

1. Can a new team member explain what this change does and why, from the code alone, in one pass?
2. Does each method/component do one thing, read top-to-bottom with guard clauses, and use domain names instead of abbreviations or magic strings?
3. Did the change delete or reuse at least as much as any concept it added — or justify the net addition?
4. Is every new concept's justification gate stated (current problem, simpler option rejected and why, ongoing cost), with a second real caller/consumer or a named boundary?
5. Could this be deleted in one pass later, or would removing it require excavating callers, flags, and configuration?

### Testing and change hygiene

- Follow test-first behavior for source changes: write a failing test or deterministic repro before implementation.
- Follow the canonical testing rule in [testing.instructions.md](../../rules/instructions/testing.instructions.md): prefer behavior-based assertions over tests that lock behavior to incidental source text.
- Keep changes scoped, explainable, and consistent with adjacent patterns.
- Update docs, contract specs, roadmap, or browser validation when the change affects those surfaces.
- If the change is user-facing or runtime-affecting, prefer the lightest practical browser proof before finishing.

## Quick Review Checklist

1. Is the change scoped and explainable?
2. Does it preserve layer boundaries and avoid cross-layer coupling?
3. Does it preserve tenant isolation, server-side authorization, and event-sourcing rules?
4. Is there a failing test or deterministic repro before implementation?
5. Does the change need docs, contract specs, roadmap, or live verification?
6. Is the runtime behavior proven with the lightest practical check?
7. Simplicity: did the change stop at the first working rung of the ladder (delete/reuse/local), and does every new concept state its justification gate with a second real caller or a named boundary?
8. Readability: can a new team member follow the flow top-to-bottom in one pass — one purpose per unit, domain names, sequential steps, comments explaining why?

## Related Repo Surfaces

- [.kilo/rules/instructions/testing.instructions.md](../../rules/instructions/testing.instructions.md)
- [.kilo/skills/dotnet-test/SKILL.md](../dotnet-test/SKILL.md)
- [.kilo/skills/csharp-functional/SKILL.md](../csharp-functional/SKILL.md)
