# Mauragas.CodeQuality documentation

Reusable .NET code-quality rules, distributed two ways so consumer repositories get the same defaults without copy-paste drift:

- **Track 1 (NuGet packages)** — compile-time C# analysis: property defaults, analyzer severities, and the custom `MCQ001`–`MCQ004` analyzers. Delivered by package reference.
- **Track 2 (synced assets)** — everything a package cannot deliver: Kilo skills and instructions, Markdown/tooling scripts, reusable GitHub workflow templates, and the consumer-owned `.editorconfig` template. Delivered by a pinned, conflict-safe file sync.

```mermaid
flowchart LR
    subgraph ThisRepo["This repository"]
        Src["src/ NuGet projects"]
        Shared["shared/ synced assets"]
    end
    subgraph Consumer["Consumer repository"]
        Build["dotnet build<br/>analyzers + severities"]
        Files["scripts/, .kilo/, workflows/<br/>checked-in files"]
    end
    Src -->|"PackageReference<br/>Mauragas.CodeQuality.Build"| Build
    Shared -->|"sync-code-quality<br/>pinned ref + lock file"| Files
```

## Which document do I need?

| Your situation                                        | Read                                    |
| ----------------------------------------------------- | --------------------------------------- |
| Adopting these rules in another repo                  | [Consumer guide](consumer-guide.md)     |
| Understanding how the packages and sync actually work | [Architecture](architecture.md)         |
| Writing code that passes MCQ001–MCQ004                | [Analyzers reference](analyzers.md)     |
| Contributing to or releasing this repository          | [Maintainer guide](maintainer-guide.md) |
| Using the Python tools (sync, formatters, coverage)   | [Python tools](python-tools.md)         |
| Something is not working as expected                  | [Troubleshooting](troubleshooting.md)   |

## The mental model in one picture

```mermaid
flowchart TD
    A["You reference<br/>Mauragas.CodeQuality.Build"] --> B["buildTransitive props<br/>AnalysisMode and friends"]
    A --> C["nuspec dependencies<br/>Sonar, Roslynator, Meziantou, Mauragas analyzers"]
    A --> D[".globalconfig<br/>curated severities"]
    A --> E["CodeMetricsConfig.txt<br/>analyzer input"]
    B --> F["Your build"]
    C --> F
    D --> F
    E --> F
    G["Your .editorconfig<br/>style + local severity overrides"] --> F
    H["Your *.codequality.txt<br/>optional no-throw allowlist"] --> F
```

Three ownership boundaries explain almost every “why didn’t that apply?” question in this repository:

1. **The package owns severities and analysis modes.** It ships a `.globalconfig` and guarded MSBuild property defaults.
2. **Your repo owns formatting and posture.** `.editorconfig` style options, `Nullable`, `TreatWarningsAsErrors`, and `GenerateDocumentationFile` are consumer-set, because packages cannot import an `.editorconfig` and SDK props are evaluated before package props.
3. **Your repo owns exceptions.** Downgrade a rule in your `.editorconfig`, allowlist a throw boundary in a `*.codequality.txt` file, or opt a project out of the property defaults — never fork the package.

Local `.editorconfig` sections win over the shipped `.globalconfig`, so every package default remains overridable without losing updates. The [consumer guide](consumer-guide.md) walks through adoption step by step; the [architecture](architecture.md) page explains how each piece flows through restore and build.
