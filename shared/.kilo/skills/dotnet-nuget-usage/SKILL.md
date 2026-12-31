---
name: dotnet-nuget-usage
description: >-
  Consume the Mauragas.CodeQuality NuGet packages (Track 1):
  PackageReference with PrivateAssets, consumer-owned
  Directory.Build.props posture, local-feed and source-mapping
  setup until nuget.org publication, .editorconfig install and
  diagnostic burn-down, and per-project opt-out. Use whenever
  adopting, referencing, pinning, or upgrading these packages
  in a .NET repository.
---

# .NET NuGet usage — Mauragas.CodeQuality.Build (Track 1)

Use this when bringing a .NET repository onto the shipped analyzer defaults, or when changing package references, versions, or feeds. Prerequisites: .NET SDK 11.0.101 or newer and a Roslyn 5.12+ compiler host (older hosts silently skip the custom analyzers).

## Reference the Build package

```xml
<PackageReference Include="Mauragas.CodeQuality.Build"
                  Version="0.1.0"
                  PrivateAssets="all" />
```

One reference per project (or centrally via central package management) pulls in `Mauragas.CodeQuality.Analyzers` (MCQ001–MCQ004), SonarAnalyzer.CSharp, Roslynator, Meziantou.Analyzer, the shipped `.globalconfig` severities, and guarded property defaults. `PrivateAssets="all"` keeps the analyzers build-time-only; they must not flow to consumers.

## Set consumer-owned build posture

In the consumer's own `Directory.Build.props` — imported before package props, so these values win:

```xml
<Nullable>enable</Nullable>
<TreatWarningsAsErrors>true</TreatWarningsAsErrors>
<GenerateDocumentationFile>true</GenerateDocumentationFile>
```

`GenerateDocumentationFile` must be consumer-set: SDK props evaluate it before package props run. The package contributes only guarded defaults when unset: `AnalysisMode=All`, `MeziantouAnalysisMode=all-warnings`, `EnforceCodeStyleInBuild=true`.

## Local feed until nuget.org publication

Until a version is published, consume from a local feed like the sample (`samples/ConsumerProof/`): pack both projects into a folder feed, point `nuget.config` at it, and pin `Mauragas.*` to that feed with package source mapping. Clear stale `~/.nuget/packages/mauragas.codequality.*` when a rebuild seems to ignore a new pack — a stale global cache can mask a missing feed.

## Install .editorconfig once, then own it

Install the one-time CLI from a clone of code-quality (`./scripts/init-editorconfig/install.sh` once), then run `init-editorconfig --dest <consumer>`, or copy `shared/templates/.editorconfig` directly. It writes only when no `.editorconfig` exists and never overwrites afterwards. Local `.editorconfig` sections win over the shipped `.globalconfig` — that precedence is the supported override mechanism.

## Burn down diagnostics by rule ID

Expect a backlog on legacy code; do not lower everything:

1. Build with `TreatWarningsAsErrors=false` if needed to see the full list without failing the build.
2. Fix or demote one rule ID at a time in `.editorconfig`, with a rationale comment next to every demotion.
3. Flip `TreatWarningsAsErrors` on when the remaining list is understood.

## Opt-out and consumer-owned extras

- Per-project opt-out: set `MauragasCodeQualityDisabled` to `true` in the consumer's `Directory.Build.props` (a `.csproj` body setting is evaluated too late). Analyzer assemblies still flow through restore via this hatch; to silence one rule, set its severity in `.editorconfig`.
- `LoggerParameterTypes.txt` (Meziantou MA0124 log-field catalog) is consumer domain data: supply your own via `AdditionalFiles`; never ship a starter copy.
- Upgrades: bump the package version (both packages version together, derived from the release tag) and burn down any new diagnostics by rule ID. Severity changes that break builds are major changes.

## Verify

- `dotnet build` succeeds with zero warnings under `TreatWarningsAsErrors=true`, or only documented demotions remain.
- The analyzers actually fire: a deliberate throw under `src/` or a known MCQ001 violation in a scratch file fails the build. If nothing fires, suspect the SDK/Roslyn host version or a stale global-packages cache first.
