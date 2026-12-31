# Mauragas.CodeQuality.Build

Opinionated, overridable .NET code-quality defaults in one package reference. MIT licensed. See the repository README for the full adoption guide.

## What you get

- Property defaults (set only when you have not set them): `AnalysisMode=All`, `MeziantouAnalysisMode=all-warnings`, `EnforceCodeStyleInBuild=true`.
- Analyzer packages: SonarAnalyzer.CSharp, Roslynator.Analyzers, Roslynator.Formatting.Analyzers, Meziantou.Analyzer, and `Mauragas.CodeQuality.Analyzers` (MCQ001-MCQ004).
- A shipped `.globalconfig` with the curated severity set (IDE/CA/RCS/MA/MCQ rules).
- `CodeMetricsConfig.txt` (CA1502/CA1506 thresholds) as `AdditionalFiles`. `LoggerParameterTypes.txt` (Meziantou MA0124 log-field catalog) is consumer-owned — supply your own as `AdditionalFiles`; it is not shipped to avoid duplicate-entry diagnostics (MA0126).

## Usage

```xml
<PackageReference Include="Mauragas.CodeQuality.Build" Version="0.1.0" PrivateAssets="all" />
```

Also install the formatting/naming `.editorconfig` from the repository templates (available in the repository, not in this package: clone the repo, install the `init-editorconfig` CLI with `scripts/init-editorconfig/install.sh`, or copy `shared/templates/.editorconfig` directly) — the package handles analyzer severities at compile time; the checked-in `.editorconfig` drives `dotnet format` and IDE style. Then set your own build posture in `Directory.Build.props`:

```xml
<Nullable>enable</Nullable>
<TreatWarningsAsErrors>true</TreatWarningsAsErrors>
<GenerateDocumentationFile>true</GenerateDocumentationFile>
```

`GenerateDocumentationFile` must be consumer-set: SDK props evaluate it before package props run, and the shipped `IDE0005` warning requires it.

## Overrides

- Downgrade a property: set it in your `Directory.Build.props` before restore — the guarded package defaults will not overwrite it.
- Downgrade one rule: set its severity in your `.editorconfig` (local sections win over the package `.globalconfig`), e.g. `dotnet_diagnostic.CA1861.severity = suggestion`.
- Opt a project out of the package property defaults and shipped `.globalconfig`: set `<MauragasCodeQualityDisabled>true</MauragasCodeQualityDisabled>` in your `Directory.Build.props` (a `.csproj` body setting is evaluated too late) or pass `-p:MauragasCodeQualityDisabled=true`. Analyzer assemblies still flow through restore; silence individual rules via `.editorconfig` severities.
