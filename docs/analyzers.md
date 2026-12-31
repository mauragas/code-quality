# Analyzers reference (MCQ001–MCQ004)

The four custom analyzers in `Mauragas.CodeQuality.Analyzers`.
All default to **Warning**. Requires a Roslyn 5.12+ host
(.NET 11 SDK / current Visual Studio). The package README
(`src/Mauragas.CodeQuality.Analyzers/README.md`) is the short
version of this page; this page adds examples.

| ID     | Rule                                                 | Opt-in? | Code fix?           |
| ------ | ---------------------------------------------------- | ------- | ------------------- |
| MCQ001 | Standard member layout                               | No      | Yes (barrier-aware) |
| MCQ002 | No explicit `throw` outside allowlisted boundaries   | Yes     | No                  |
| MCQ003 | No `ThrowIf*` helpers outside allowlisted boundaries | Yes     | No                  |
| MCQ004 | Nullable suppression `!` needs a rationale           | No      | No                  |

## MCQ001 — Standard member layout

Members must appear in canonical bucket order. Within a bucket:
public, then internal/protected, then private (most restrictive
modifier wins, so `private protected` is private). There is no
alphabetical ordering.

```mermaid
flowchart LR
    A["constants"] --> B["static fields<br/>+ static ctor"]
    B --> C["static events /<br/>properties / operators"]
    C --> D["non-private<br/>static methods"]
    D --> E["instance fields"]
    E --> F["constructors<br/>+ finalizers"]
    F --> G["events / delegates"]
    G --> H["properties / indexers"]
    H --> I["methods"]
    I --> J["nested types"]
```

Bad — constructor must come before the property:

```csharp
public sealed class Bad
{
    public string Name { get; } = string.Empty;

    public Bad()
    {
    }
}
```

The diagnostic reads `Member 'Bad()' should appear before 'Name'`.

### The code fix, and its barriers

Fix/Fix All reorders **movable runs** between barrier members.
Barriers stay exactly in place because moving them would change
program semantics or destroy information:

- fields and event fields (initializers run in textual order),
- nested types, destructors, static constructors,
- expression-bodied properties/indexers and operators,
- members carrying `//` or `/* */` comments.

Documentation comments (`///`) are *preserved* by the fix, as is
the file’s line-ending style. If a violation is caused by a
barrier member, the fix reorders what it safely can and may
leave the barrier move for you — fix, rebuild, repeat.

Not offered (and the rule is skipped) for: `partial` or
generated types, types whose member list contains preprocessor
directives, and types with explicit interface implementations.

## MCQ002 / MCQ003 — Opt-in no-throw policy

MCQ002 flags `throw ...;`, `throw;`, `throw expr;`, and `throw`
expressions. MCQ003 flags `ArgumentException.ThrowIf*` helpers
(including `ArgumentNullException.ThrowIfNull` and
`ObjectDisposedException.ThrowIf`).

### Activation

With **no** `*.codequality.txt` file supplied, both rules are
silent. Supplying any such file as `AdditionalFiles` — even a
comment-only one — activates the policy with an empty allowlist:
every throw outside listed boundaries is then reported. That
comment-only file is the recommended ratchet for legacy code.

Only files under a `src/` directory are analyzed
(case-insensitive segment match; `src/tools/` excluded). If your
sources live elsewhere, rename the root or disable the rules.

### Allowlist format and matching

One entry per line: `pathFragment|Kind|Reason` where Kind is
`Throw`, `ThrowIfNull`, or `ThrowIf` (case-insensitive).

```text
src/MyApp/Program.cs|Throw|Startup fails fast without required config.
src/MyApp/Adapters/|Throw|Adapters translate SDK exceptions at the edge.
Sample.cs|ThrowIfNull|Framework boundary argument checks.
```

Matching is case-insensitive on the normalized (`\` → `/`) path:

- A bare file name must align with whole path segments:
  `ample.cs` does **not** allow `src/Sample.cs`; `Sample.cs` does.
- Multi-segment fragments may suffix-match:
  `Infrastructure/DependencyInjection.cs` allows
  `...Example.Infrastructure/DependencyInjection.cs`.
- Kinds are independent: a `Throw` entry never suppresses
  MCQ003, and vice versa.

Every entry needs a non-empty reason — boundaries are reviewed
decisions, not silence.

## MCQ004 — Nullable suppression rationale

Every `!` needs a nearby comment containing a whole-word
rationale term, or a verified framework-boundary attribute.

Good:

```csharp
// Safe because the factory assigns the value before use.
return name!;
```

Bad (no rationale, and `unsafe` does not count as `safe`):

```csharp
// unsafe hack
return name!;
```

Rules of the heuristic:

- Window: same line, or up to two lines before the expression.
- Terms (whole-word, case-insensitive): `assigned`, `because`,
  `before use`, `boundary`, `framework`, `guarantee`,
  `guaranteed`, `initialized`, `injected`, `lifecycle`, `safe`.
- Documentation comments count; string literals never do.
- Exempt: `= null!` / `= default!` initializers on members with
  a **semantically verified** Blazor boundary attribute in the
  `Microsoft.AspNetCore.Components` namespace — `[Inject]`,
  `[Parameter]`, `[CascadingParameter]`,
  `[SupplyParameterFromQuery]`. A hand-rolled `[Foo.Inject]`
  lookalike does not exempt.

## Turning a rule off or down

Prefer a scoped severity in your `.editorconfig` (local sections
win over the shipped `.globalconfig`) over disabling the package:

```ini
[*.cs]
dotnet_diagnostic.MCQ004.severity = suggestion
# or, for one legacy folder:
[src/Legacy/**.cs]
dotnet_diagnostic.MCQ001.severity = none
```

See the [consumer guide](consumer-guide.md) for the legacy
burn-down workflow.
