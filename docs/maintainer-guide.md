# Maintainer guide

Working in this repository: layout, tests, local packaging proof, and the release path. For consumer adoption see the [consumer guide](consumer-guide.md).

## Prerequisites

- .NET SDK **11.0.101** (`global.json`, `latestPatch` roll-forward).
- Python **3.10+** (3.12 in CI) for the tooling and tests.
- Node 20+ with `markdownlint-cli@0.44.0` for docs linting.

## Repository layout

| Path                                            | Purpose                                                                                                          |
| ----------------------------------------------- | ---------------------------------------------------------------------------------------------------------------- |
| `Directory.Build.props`                         | This repo’s own build posture **and the single version source** (package `Version`, analyzer versions)           |
| `src/Mauragas.CodeQuality.Analyzers/`           | MCQ001–MCQ004 implementations + `AnalyzerReleases.*.md`                                                          |
| `src/Mauragas.CodeQuality.Analyzers.CodeFixes/` | MCQ001 code fix; packed into the analyzer package by an inner MSBuild target (a ProjectReference would cycle)    |
| `src/Mauragas.CodeQuality.Build/`               | Umbrella package: `buildTransitive/*.props`, `.globalconfig`, `CodeMetricsConfig.txt`                            |
| `shared/`                                       | Track 2 assets: skills, instructions, scripts, workflow templates, `.editorconfig` template, `sync-manifest.txt` |
| `scripts/sync-code-quality/`                    | Track 2 pinned sync (pip-installable CLI, not synced) + its tests                                                |
| `scripts/format-markdown/`                      | Specialized learning-repo formatter (not synced)                                                                 |
| `scripts/init-editorconfig/`                    | One-time `.editorconfig` template installer (pip-installable CLI, not synced)                                    |
| `samples/ConsumerProof/`                        | Real minimal consumer; the manual proof harness                                                                  |
| `tests/`                                        | Analyzer tests (`Mauragas.CodeQuality.Analyzers.Tests`) + Python tests (`tests/python/`)                         |
| `.github/workflows/`                            | `ci.yml` (push/PR) and `publish-nuget.yml` (tag)                                                                 |

## Running everything

```bash
# All .NET tests (65+ analyzer/code-fix cases)
dotnet test Mauragas.CodeQuality.slnx

# Python suites (run all three)
python3 -m unittest discover -s scripts/format-markdown/tests
python3 -m unittest discover -s scripts/sync-code-quality/tests
python3 -m unittest discover -s tests/python
```

CI (`.github/workflows/ci.yml`) runs exactly these plus a pack of both packages on every push to `main` and pull request.

## Proving a packaging change locally

Pack to a local feed and build the sample against *only* that feed (source mapping pins `Mauragas.*` there):

```bash
dotnet pack src/Mauragas.CodeQuality.Analyzers/Mauragas.CodeQuality.Analyzers.csproj --output local-feed
dotnet pack src/Mauragas.CodeQuality.Build/Mauragas.CodeQuality.Build.csproj --output local-feed
dotnet build samples/ConsumerProof/ConsumerProof.csproj
```

Clear `~/.nuget/packages/mauragas.codequality.*` first when in doubt — a stale global cache can mask a missing feed. A clean sample build plus a deliberately bad `src/Bad.cs` failing with MCQ001 is the manual equivalent of the publish smoke test.

## Changing Track 2 assets

1. Edit the file under `shared/`.
2. If you **added** a file, add its `shared/`-relative path to `shared/sync-manifest.txt` (POSIX paths only — no `..`, no backslashes) and cover the sync behavior in `scripts/sync-code-quality/tests/test_sync_code_quality.py`.
3. Run the sync tests, then sync into a scratch consumer and `--check` it.

Files not in the manifest never reach consumers; files removed from it are reported as orphans by sync and left in place.

## Changing shipped severities or defaults

- Package severities live in `src/Mauragas.CodeQuality.Build/buildTransitive/Mauragas.CodeQuality.globalconfig` (top level only — no `[*]` section). Consumer wins are via `.editorconfig`, by design.
- Formatting/naming options live in `shared/templates/.editorconfig`. If you change one, regenerate `samples/ConsumerProof/.editorconfig` from it so the sample keeps proving the shipped template.
- Version/tool bumps happen in one place: `Directory.Build.props` (`Version`, `SonarAnalyzerVersion`, `RoslynatorVersion`, `MeziantouAnalyzerVersion`, `MicrosoftCodeAnalysisVersion`).

## Release flow

```mermaid
sequenceDiagram
    participant Tag as git tag vX.Y.Z
    participant Test as publish: test job
    participant Pack as publish: pack job
    participant Smoke as fresh consumer
    participant NuGet as nuget.org
    Tag->>Test: dotnet test + Python suites<br/>(no id-token permission)
    Test->>Pack: needs: test
    Pack->>Pack: version from tag (-p:Version)<br/>pack both projects, assert 2 nupkgs
    Pack->>Smoke: build clean sample from artifacts only
    Smoke->>Smoke: bad MCQ001 file must fail the build
    Smoke->>NuGet: OIDC trusted publishing, no --skip-duplicate
```

Steps:

1. (One-time) Configure the nuget.org trusted-publishing (OIDC) policy for this repo/workflow/package IDs.
2. Bump `Version` in `Directory.Build.props` if the tag should also work for local packs without `-p:Version`.
3. Move shipped rules in `AnalyzerReleases.Unshipped.md` to `AnalyzerReleases.Shipped.md` under the new release heading (RS2008 tracks this).
4. Tag `vX.Y.Z` and push. The workflow derives the package version from the tag — never hardcode a version in the workflow or csprojs.
5. Post-publish: point consumers at nuget.org, re-run Track 2 sync at the new tag, and re-check diagnostic parity in the sample.

## Versioning policy

- **Major**: severity changes that fail existing builds, diagnostic-ID changes.
- **Minor**: new (opt-in) rules.
- **Patch**: analyzer tool version bumps (Sonar/Roslynator/ Meziantou advance with the package; consumers inherit).

## Workflow inventory

| Workflow                              | Trigger             | Purpose                                                               |
| ------------------------------------- | ------------------- | --------------------------------------------------------------------- |
| `.github/workflows/ci.yml`            | push to `main`, PRs | tests + pack, contents:read only                                      |
| `.github/workflows/publish-nuget.yml` | `v*` tags           | test → pack at tag version → smoke → OIDC push                        |
| `shared/workflows/coverage-gate.yml`  | `workflow_call`     | coverage policy check for consumers                                   |
| `shared/workflows/docs-and-lint.yml`  | `workflow_call`     | format + lint changed Markdown, fail on uncommitted formatter changes |
| `shared/workflows/duplication.yml`    | `workflow_call`     | jscpd duplication gate for consumers                                  |

All actions are SHA-pinned; update pins deliberately (see the comments next to each `uses:` line).
