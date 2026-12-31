# Architecture

How this repository is put together, and how each piece reaches a consumer. Read this before changing packaging, sync behavior, or severity defaults.

## Repository map

| Path                                            | Owns                                                                                    | Shipped to consumers?                               |
| ----------------------------------------------- | --------------------------------------------------------------------------------------- | --------------------------------------------------- |
| `src/Mauragas.CodeQuality.Build/`               | The umbrella package: `buildTransitive` props, `.globalconfig`, `CodeMetricsConfig.txt` | Yes — NuGet package                                 |
| `src/Mauragas.CodeQuality.Analyzers/`           | MCQ001–MCQ004 analyzers                                                                 | Yes — NuGet package                                 |
| `src/Mauragas.CodeQuality.Analyzers.CodeFixes/` | MCQ001 code fix (packed inside the analyzer package)                                    | Yes — inside the analyzer package                   |
| `shared/`                                       | Skills, instructions, scripts, workflow templates, `.editorconfig` template             | Yes — Track 2 sync (per `shared/sync-manifest.txt`) |
| `scripts/format-markdown/`                      | Specialized learning-repo Markdown formatter + its tests                                | No — maintainer tool                                |
| `scripts/init-editorconfig/`                    | One-time `.editorconfig` template installer (pip-installable CLI)                       | Installed manually                                  |
| `scripts/sync-code-quality/`                    | Track 2 pinned sync with lock file (pip-installable CLI) + its tests                    | Installed manually                                  |
| `samples/ConsumerProof/`                        | Minimal real consumer used as proof                                                     | No — example only                                   |
| `tests/`                                        | Analyzer tests and Python tool tests                                                    | No                                                  |
| `.github/workflows/`                            | CI and tag-triggered publishing                                                         | No (this repo only)                                 |

## Track 1: how a package reference becomes analysis

```mermaid
flowchart TD
    Cons["Consumer project<br/>PackageReference Build"] --> Restore["NuGet restore"]
    Restore --> Deps["nuspec dependencies<br/>Sonar / Roslynator / Meziantou / Mauragas.Analyzers"]
    Restore --> Props["buildTransitive .props<br/>guarded property defaults"]
    Restore --> Cfg["Mauragas.CodeQuality.globalconfig<br/>GlobalAnalyzerConfigFiles"]
    Deps --> Build["dotnet build"]
    Props --> Build
    Cfg --> Build
    Local["Consumer Directory.Build.props<br/>evaluated first, wins when set"] --> Build
    LocalCfg["Consumer .editorconfig<br/>sections win over .globalconfig"] --> Build
```

Design constraints that force this shape (each was verified):

- **`PackageReference` items in a `.props` file do not flow through restore.** Analyzer flow is therefore declared as real nuspec dependencies of `Mauragas.CodeQuality.Build`, never in the shipped props.
- **A `.globalconfig` has no `[*]` section.** A bare `[*]` header is invalid there and its options are ignored, so shipped severities sit at top level.
- **`.editorconfig` cannot be imported from a package.** Formatting/naming therefore ships as a consumer-owned template (`shared/templates/.editorconfig`), installed once.
- **SDK props run before package props.** `GenerateDocumentationFile` is consumer-owned for this reason; setting `<MauragasCodeQualityDisabled>` in a `.csproj` body is likewise too late (use `Directory.Build.props` or `-p:`).

The Build project’s own empty placeholder assembly exists only so the nuspec dependency group matches (NU5128); with the recommended `PrivateAssets="all"` reference it never becomes a compile asset.

Versioning is single-sourced: `Directory.Build.props` at the repo root defines `Version` plus every analyzer/tool version. The publish workflow overrides `Version` from the git tag, so the tag, both nupkgs, and the inter-package dependency always agree.

```mermaid
flowchart LR
    Tag["git tag v0.2.0"] -->|"-p:Version=0.2.0"| PackA["Pack Analyzers 0.2.0"]
    Tag -->|"-p:Version=0.2.0"| PackB["Pack Build 0.2.0"]
    PackB --> Dep["nuspec dependency<br/>Analyzers 0.2.0"]
    PackA --> Dep
```

## Track 2: how sync delivers files

```mermaid
sequenceDiagram
    participant You as Maintainer / consumer
    participant Sync as sync-code-quality
    participant Git as this repo at pinned ref
    participant Dest as consumer repo
    You->>Sync: --dest consumer --ref v0.1.0
    Sync->>Git: manifest + each listed file (git show ref:path)
    Git-->>Sync: pinned bytes (hard error if unreadable)
    Sync->>Dest: compare with .code-quality.lock hashes
    alt locally modified and no --force
        Sync-->>You: exit 2, list conflicting files
    else clean
        Sync->>Dest: atomic write, contained inside dest root
        Sync->>Dest: rewrite .code-quality.lock (ref, SHA, hashes)
        Sync-->>You: synced N file(s)
    end
```

Key properties:

- The manifest (`shared/sync-manifest.txt`) is the contract: only listed paths sync, and dest paths mirror `shared/` layout (e.g. `shared/scripts/format-md.py` → `scripts/format-md.py`).
- Pinned reads come from git, fallbacks are loud, and writes are atomic and contained (symlinks escaping the dest root are refused).
- The lock file is the conflict detector: it records what sync last wrote, so local edits are distinguishable from drift.
- Deletions are never propagated; removed manifest entries are reported as orphans.

## The two formatters (intentional split)

|          | Generic (`shared/scripts/format-md.py`)                                     | Specialized (`scripts/format-markdown/format-md.py`)                                         |
| -------- | --------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------- |
| Audience | Synced to every Track 2 consumer                                            | Maintainer’s learning repo only                                                              |
| Pipeline | whitespace, paragraph unwrap, Mermaid labels, table alignment, markdownlint | generic steps plus Q&A structure, renumbering, DP-420 anchors, learning-structure validation |
| Config   | `.code-quality.json` exclusions                                             | hardcoded learning conventions                                                               |

Shared table/fence handling is fixed in both; learning-specific rules live only in the specialized tool. See [Python tools](python-tools.md).

## Precedence summary

```mermaid
flowchart TD
    A["1. Consumer Directory.Build.props<br/>posture properties"] --> E["Effective build"]
    B["2. Package props<br/>guarded defaults, only fill gaps"] --> E
    C["3. Consumer .editorconfig<br/>style + local severities"] --> E
    D["4. Package .globalconfig<br/>curated severities"] --> E
    E --> F["Analyzers run:<br/>fix or demote by rule ID"]
```

1. Consumer `Directory.Build.props` beats package props.
2. Consumer `.editorconfig` sections beat the package `.globalconfig`.
3. Everything else is overridable by severity — that is the supported escape instead of forking.
