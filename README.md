# Mauragas.CodeQuality

Reusable .NET code-quality rules so other repos get them by package reference and pinned sync instead of copy-paste. MIT licensed.

Full documentation lives in [`docs/`](docs/README.md): the [consumer guide](docs/consumer-guide.md) for adopting these rules, [architecture](docs/architecture.md) for how packaging and sync work, the [analyzers reference](docs/analyzers.md), [Python tools](docs/python-tools.md), the [maintainer guide](docs/maintainer-guide.md), and [troubleshooting](docs/troubleshooting.md).

Two tracks:

- **Track 1 — NuGet packages** (`src/`): build-time C# quality.
  - `Mauragas.CodeQuality.Build` — property defaults (`AnalysisMode=All`,
    `MeziantouAnalysisMode=all-warnings`, `EnforceCodeStyleInBuild=true`, all
    condition-guarded), analyzer package dependencies (Sonar, Roslynator, Meziantou, and the
    custom analyzers), a curated `.globalconfig` severity set, and the
    `CodeMetricsConfig.txt` analyzer input. (`LoggerParameterTypes.txt` stays
    consumer-owned; see the package README.)
  - `Mauragas.CodeQuality.Analyzers` — custom Roslyn analyzers `MCQ001` (member layout, with
    code fix), `MCQ002`/`MCQ003` (opt-in no-throw policy — active only when a
    `*.codequality.txt` allowlist is supplied, and only for files under `src/`),
    `MCQ004` (nullable-suppression rationale).
- **Track 2 — synced assets** (`shared/`): opinionated Kilo skills/instructions (event-sourcing/functional defaults; declare companion libraries such as Maybe/Shouldly in your repo), `format-md.py`, `kilo_squad.py`, coverage checker, reusable workflow templates, and the consumer-owned `.editorconfig` template. (`scripts/format-markdown/` is a separate, specialized learning-repo formatter maintained in this repo; it is not synced to consumers.) Consumers receive them with the `sync-code-quality` CLI (pinned ref, lock file, conflict-safe) — see `shared/sync-manifest.txt`.

## Adoption (Track 1)

1. Add the package (once published; until then use a local feed — see `samples/`):

```xml
<PackageReference Include="Mauragas.CodeQuality.Build" Version="0.1.0" PrivateAssets="all" />
```

1. Install the formatting/naming `.editorconfig` once (never overwritten afterwards; the installer and template ship in this repository, not in the NuGet package, so clone the repo, install the CLI once, or copy `shared/templates/.editorconfig` directly):

```bash
./scripts/init-editorconfig/install.sh   # once, from a clone
init-editorconfig --dest /path/to/consumer
```

1. Set your build posture in `Directory.Build.props` (consumer-owned by design):

```xml
<Nullable>enable</Nullable>
<TreatWarningsAsErrors>true</TreatWarningsAsErrors>
<GenerateDocumentationFile>true</GenerateDocumentationFile>
```

`GenerateDocumentationFile` must be consumer-set: SDK props evaluate it before package props run, and the shipped `IDE0005` warning requires it.

## Overrides

- Property default: pre-set it in `Directory.Build.props` — package defaults are guarded (`Condition="'$(AnalysisMode)' == ''"`).
- Single rule: set its severity in your `.editorconfig`; local sections win over the package `.globalconfig` (proven in `samples/`).
- Package property defaults off for a project: set `<MauragasCodeQualityDisabled>true</MauragasCodeQualityDisabled>` in your `Directory.Build.props` (setting it in the `.csproj` body is too late — package props import first) or pass `-p:MauragasCodeQualityDisabled=true`. This disables the property defaults and the shipped `.globalconfig` only; the analyzer assemblies themselves still flow through restore, so silence individual rules via `.editorconfig` severities.
- Legacy-code burn-down: start with `TreatWarningsAsErrors=false`, fix by rule ID in batches, then flip it on. Demote noisy rules in `.editorconfig` sections with a rationale comment instead of forking the package.

## Track 2 sync

```bash
./scripts/sync-code-quality/install.sh   # once, from a clone
sync-code-quality --source /path/to/code-quality-clone --dest /path/to/consumer --ref v0.1.0
sync-code-quality --source /path/to/code-quality-clone --dest /path/to/consumer --ref v0.1.0 --check
```

Sync refuses to overwrite locally modified synced files (exit 2) unless `--force` is given; `.code-quality.lock` records ref + per-file SHA-256. Bump by re-running at a newer tag and reviewing the diff as a PR.

## Versioning

Packages version together, derived from the release tag (`-p:Version` in the publish workflow; local builds use the single `Version` property in `Directory.Build.props`). Major: severity changes that fail existing builds, diagnostic-ID changes. Minor: new opt-in rules. Patch: analyzer tool version bumps (Sonar/Roslynator/Meziantou advance with the package — consumers inherit on upgrade).

## Design notes (verified spikes)

- A `.globalconfig` ships analyzer severities through a package via `GlobalAnalyzerConfigFiles`; its options sit at top level — a bare `[*]` section header is **invalid** there and ignored.
- `PackageReference` items inside a `.props` file do **not** flow through restore; analyzer flow is via real nuspec dependencies of `Mauragas.CodeQuality.Build`.
- `.editorconfig` cannot be imported from a package; formatting/naming therefore ships as the consumer-owned template (`shared/templates/.editorconfig`, ~600 lines of formatting and naming options; analyzer severities live in the package `.globalconfig`). Style-option severities in the template and diagnostic severities in the `.globalconfig` are tuned in two files by design.

## Publishing

Pushing a `v<version>` tag runs `.github/workflows/publish-nuget.yml`: tests run first (no OIDC token in that job), then both packages are packed at the tag-derived version, smoke-tested in a fresh consumer built only from the packed artifacts, and pushed to nuget.org via OIDC trusted publishing (no stored API key, no `--skip-duplicate`).

Owner prerequisite (one-time): configure a trusted-publishing policy on nuget.org for this repository/workflow/package IDs. After the first publish, point consumers' package references at nuget.org and re-run the diagnostic parity diff.
