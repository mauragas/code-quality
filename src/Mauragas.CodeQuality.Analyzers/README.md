# Mauragas.CodeQuality.Analyzers

Custom Roslyn analyzers for .NET codebases. MIT licensed. See the repository README for the full adoption guide. Requires a Roslyn 5.12+ compiler host (.NET 11 SDK / current Visual Studio); older hosts cannot load these analyzers.

| ID     | Rule                                                                                                                                                                                | Default               |
| ------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------- |
| MCQ001 | Members follow the standard layout (see below). Includes a code fix.                                                                                                                | Warning               |
| MCQ002 | No explicit `throw` outside allowlisted boundaries. Opt-in: **inactive until a `*.codequality.txt` allowlist file is supplied**.                                                    | Warning when opted in |
| MCQ003 | No `ArgumentException.ThrowIf*` helpers (incl. `ArgumentNullException.ThrowIfNull`, plus `ObjectDisposedException.ThrowIf`) outside allowlisted boundaries. Opt-in, same allowlist. | Warning when opted in |
| MCQ004 | Nullable suppression (`!`) requires a nearby rationale comment (including a documentation comment), or a semantically verified Blazor framework-boundary attribute.                 | Warning               |

## MCQ001 Member layout

Canonical order: constants, static readonly fields, static fields, static constructors, static events, static properties, operators/conversions, non-private static methods, instance fields, instance constructors, finalizers, events/delegates, properties/indexers, methods, nested types last. Within a bucket, public members sort before internal/protected, then private (`private protected` counts as private — the most restrictive modifier wins); there is no alphabetical ordering.

The code fix reorders movable runs between barrier members. Fields, nested types, destructors, static constructors, expression-bodied properties/indexers, and members carrying `//` or `/* */` comments cannot move safely (field initializers run in textual order) and stay in place as barriers, so a fix can leave a barrier-related violation for a follow-up manual move. Documentation comments (`///`) are preserved by the fix. The fix also preserves the file's line-ending style and is not offered for partial or generated types, types containing preprocessor directives in their member list, or types with explicit interface implementations.

## MCQ002/MCQ003 No-throw policy

Opt-in: with **no** `*.codequality.txt` file present, MCQ002/MCQ003 report nothing. Once any such file is supplied as `AdditionalFiles` (even comment-only), the policy is active with an empty allowlist unless entries are listed. The policy analyzes only files under a `src/` directory (case-insensitive segment match, excluding `src/tools/`); consumers using a different source root layout should disable these rules or rename the root.

Each non-blank, non-comment line is `pathFragment|Throw-or-ThrowIfNull|reason` (kind is case-insensitive; `ThrowIf` is accepted as an alias):

```text
src/MyApp/Program.cs|Throw|Startup validation must fail the host when required configuration is absent.
src/MyApp/Infrastructure/Adapters/|Throw|Adapters translate SDK exception contracts at external boundaries.
Sample.cs|ThrowIfNull|Framework boundary argument checks.
```

Matching is case-insensitive on the normalized (`\` → `/`) path. A bare file name fragment must align with whole path segments (`ample.cs` does not allow `src/Sample.cs`); multi-segment fragments may suffix-match (`Infrastructure/DependencyInjection.cs` allows `...Example.Infrastructure/DependencyInjection.cs`).

## MCQ004 Nullable suppression rationale

`!` is permitted when a comment within two lines before the expression (or on the same line) contains a whole-word rationale term: `assigned`, `because`, `before use`, `boundary`, `framework`, `guarantee`, `guaranteed`, `initialized`, `injected`, `lifecycle`, or `safe` (`unsafe` does not count). Documentation comments count. String literals never count.

Suppression of `null`/`default` in a member initializer is also exempt when the member carries a semantically verified framework-boundary attribute in the `Microsoft.AspNetCore.Components` namespace: `[Inject]`, `[Parameter]`, `[CascadingParameter]`, or `[SupplyParameterFromQuery]`. A user-defined lookalike attribute does not exempt the suppression.

## Usage

```xml
<PackageReference Include="Mauragas.CodeQuality.Analyzers" Version="0.1.0" PrivateAssets="all" />
```

Or simply reference `Mauragas.CodeQuality.Build`, which brings this package in transitively.
