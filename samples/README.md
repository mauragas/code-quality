# Sample consumer proof


`ConsumerProof/` is a minimal classlib that consumes `Mauragas.CodeQuality.Build` 0.1.0 from
the local feed (`../local-feed`, see its `nuget.config`). It is proof, not shipped product.

Verified behavior (2026-12-16, SDK 11.0.101):

- Clean code builds with zero warnings under `TreatWarningsAsErrors`.
- A deliberately bad file under `src/` fails the build with, among others:
  `MCQ001` (member layout), `MCQ002` (throw with an active comment-only allowlist),
  `IDE0005` (unused using — from the package `.globalconfig`), `IDE0008` (`var` — from the
  thin `.editorconfig` style options), `CA1508`/`CA1822`/`CA1823` (built-in CA),
  `S1144`/`S2325`/`S2933` (SonarAnalyzer).
- Appending `[*.cs] dotnet_diagnostic.MCQ001.severity = none` (and IDE0005) to the consumer
  `.editorconfig` removes exactly those diagnostics: local sections win over the package
  `.globalconfig`.

The bad file was removed after capturing the output; re-add it under `src/Bad.cs` to replay.

## Building the sample from a fresh clone

The sample consumes `Mauragas.CodeQuality.Build` only from `../../local-feed`
(source mapping pins `Mauragas.*` there). Populate that feed first, from the
repository root:

```bash
dotnet pack src/Mauragas.CodeQuality.Analyzers/Mauragas.CodeQuality.Analyzers.csproj --output local-feed
dotnet pack src/Mauragas.CodeQuality.Build/Mauragas.CodeQuality.Build.csproj --output local-feed
dotnet build samples/ConsumerProof/ConsumerProof.csproj
```

(`local-feed/` is gitignored; a stale global NuGet cache can mask a missing
feed, so clear `~/.nuget/packages/mauragas.codequality.build` when in doubt.)
