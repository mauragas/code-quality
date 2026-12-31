---
name: clean-architecture-check
description: >-
  Verify Clean Architecture dependency direction in a .NET
  solution by deriving the layer graph from .csproj
  ProjectReferences instead of trusting docs. Use when
  adding/reviewing a ProjectReference, moving types between
  layers, scaffolding a project, or auditing boundary
  violations (ports/adapters, composition at the edge,
  mapping at boundaries).
---

# Clean Architecture check — derive, don't trust

Dependencies point inward only; composition happens only in hosts. This skill verifies that against the actual `.csproj` graph and code, without hardcoding any one repo's project names: first derive the target repo's layer map (from its docs/instructions and the project files), then run the checks below against it.

## When to use

- Adding or reviewing a `<ProjectReference>` anywhere.
- Moving types between core/domain, UI, infrastructure, and host projects.
- Scaffolding a new project and verifying allowed references before writing code.
- Auditing for infrastructure types leaking into inner layers or UI.

## Procedure

### 1. Derive the layer map from the project files

```bash
grep -E "ProjectReference|TargetFramework" src/**/*.csproj
```

Build the allowed-references table from what the `.csproj` files actually declare, cross-checked against the repo's architecture docs/instructions. Inner (domain/core) projects reference nothing outward; adapters reference only the ports they implement; hosts reference everything they compose. Flag any reference not in the derived table, and any pre-existing exception explicitly recorded as an exception — an exception is not a precedent for new projects.

### 2. Check code-level violations

Adapt the greps to the derived map (inner layer = project(s) that must stay platform-free):

```bash
# Inner layer must never touch platform implementations
grep -rn "Microsoft.Data.Sqlite\|IJSRuntime\|HttpClient\|DbContext" <inner-project> --include="*.cs"

# UI layer must never touch infrastructure implementations
grep -rn "<InfrastructureNamespace>\|Sqlite" <ui-project> --include="*.cs" --include="*.razor" --include="*.razor.cs"

# Nothing outside hosts may compose adapters with new
grep -rn "new Sqlite\|new HttpClient\|new.*Adapter" <inner-and-ui-projects> --include="*.cs"
```

A new hit is a finding, not background noise.

### 3. Verify port placement

- Ports (repository/store/boundary interfaces) live in the inner layer; implementations live in adapter projects or host-local stubs where a platform cannot support the capability.
- Domain models and outcomes live in the inner layer.
- Port signatures expose inner-layer models and typed outcomes — never SDK/storage/transport types (`DbContext`, raw JSON, `HttpResponseMessage`).

### 4. Verify composition stays at the edge

- DI wiring lives in host `Program.cs`/composition roots; services and components receive dependencies via constructors. `new` of an adapter inside a service method is a violation.
- Shared UI must not hardcode host-specific URLs, file paths, or infrastructure types; it calls injected services/ports.

### 5. Verify mapping at the boundary

- Storage rows, browser/local payloads, HTTP JSON, CSV rows, and JS-interop data are converted to validated inner-layer models inside the adapter, before crossing inward. Transport/persistence types must not leak inward as return types.

## Common violations

| Violation                                        | How to detect                              | Fix                                                                                                                     |
| ------------------------------------------------ | ------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------- |
| Inner layer references an infrastructure project | `.csproj` gains a `ProjectReference`       | Move the port inward, implementation outward                                                                            |
| UI queries storage/browser directly              | Storage type used in UI project            | Call the inner port through an injected state/service                                                                   |
| Adapter composed inside a service                | `new <Adapter>` in inner/UI code           | Register in host composition, inject the port                                                                           |
| New infrastructure project for one call site     | Single-consumer project in the diff        | Extend the owning adapter; promote only with a second consumer (simplicity ladder in `coding-architecture-conventions`) |
| Host-specific URL/path hardcoded in shared UI    | Literal in `.razor`/UI code                | Inject the owning port/service                                                                                          |
| SDK/storage type in a port signature             | `DbContext`/raw JSON on an inner interface | Translate inside the adapter; expose models + typed outcomes                                                            |

## Verify

After any reference or placement change, the repo's own format/build/test commands must be green with zero warnings. Pair with the `coding-architecture-conventions` skill for the simplicity gate before adding any new project.
