# Consumer guide: adopting the rules in your repository

This guide is for a team bringing a *different* .NET repository onto these defaults. It covers Track 1 (NuGet) and Track 2 (synced assets) in the order you should adopt them. For how the pieces work internally, see [Architecture](architecture.md); for rule details, see the [Analyzers reference](analyzers.md).

## Prerequisites

- .NET SDK **11.0.101 or newer patch** (`rollForward: latestPatch` in this repo’s `global.json`; consumers may pin their own).
- A Roslyn **5.12+** compiler host, because the custom analyzers target it (.NET 11 SDK / current Visual Studio). Older hosts silently skip the analyzers — see [Troubleshooting](troubleshooting.md) if MCQ rules never fire.
- Python **3.10+** for the Track 2 scripts (3.12 in CI).

## Adoption overview

```mermaid
flowchart TD
    A["1. Reference<br/>Mauragas.CodeQuality.Build"] --> B["2. Set build posture<br/>Directory.Build.props"]
    B --> C["3. Install .editorconfig<br/>once, then consumer-owned"]
    C --> D["4. Build and burn down<br/>diagnostics by rule ID"]
    D --> E["5. Optional: activate<br/>no-throw policy"]
    E --> F["6. Optional: Track 2 sync<br/>skills, scripts, workflows"]
    F --> G["7. Pin and upgrade<br/>by tag"]
```

Steps 1–4 are the minimum viable adoption. Steps 5–7 layer the opt-in policy and the synced assets on top.

## Track 1: NuGet packages

### Step 1 — Reference the Build package

Add one reference per project (or centrally, via central package management):

```xml
<PackageReference Include="Mauragas.CodeQuality.Build"
                  Version="0.1.0"
                  PrivateAssets="all" />
```

That single reference pulls in, through nuspec dependencies:

- `Mauragas.CodeQuality.Analyzers` (MCQ001–MCQ004),
- SonarAnalyzer.CSharp, Roslynator.Analyzers (+ formatting), Meziantou.Analyzer,
- the shipped `.globalconfig` severities and `CodeMetricsConfig.txt` (via `buildTransitive` props),
- guarded property defaults (next step).

`PrivateAssets="all"` is the recommended form: the analyzers run at build time only and must not flow into your consumers.

Until a version is published to nuget.org, consume from a local feed exactly like the sample does (`samples/ConsumerProof/`): pack both projects into a folder, point a `nuget.config` at it, and pin `Mauragas.*` to that feed with package source mapping.

### Step 2 — Set your build posture

In your **consumer-owned** `Directory.Build.props` (important: this file is imported *before* package props, so values set here win over the package’s guarded defaults):

```xml
<Project>
  <PropertyGroup>
    <Nullable>enable</Nullable>
    <TreatWarningsAsErrors>true</TreatWarningsAsErrors>
    <GenerateDocumentationFile>true</GenerateDocumentationFile>
  </PropertyGroup>
</Project>
```

Why these three are yours, not the package’s:

- `Nullable` and `TreatWarningsAsErrors` are project posture.
- `GenerateDocumentationFile` **must** be consumer-set: SDK props evaluate it before package props run, and the shipped `IDE0005` (unused using) warning requires documentation generation to be on.

The package contributes three guarded defaults only when unset: `AnalysisMode=All`, `MeziantouAnalysisMode=all-warnings`, and `EnforceCodeStyleInBuild=true`.

### Step 3 — Install the `.editorconfig` template (once)

Clone this repository (the template and installer ship here, not in the NuGet package), install the CLI once, then run:

```bash
./scripts/init-editorconfig/install.sh   # once, from a clone
init-editorconfig --dest /path/to/consumer
```

The installer writes `.editorconfig` only when none exists and never overwrites afterwards — from that moment the file is yours: review it, tune severities, add path sections. It carries formatting/naming options plus a `[*.razor.cs]` section that silences Razor code-behind false positives. Copying `shared/templates/.editorconfig` directly is equivalent.

### Step 4 — Build, then burn down by rule ID

Expect a diagnostic backlog on legacy code. Do **not** start by lowering everything:

1. Build with `TreatWarningsAsErrors=false` if you must see the full list without failing the build.
2. Fix or demote **one rule ID at a time** in `.editorconfig` sections, with a rationale comment next to each demotion.
3. Flip `TreatWarningsAsErrors` on when the remaining list is understood.

```ini
# Legacy batch: CA1861 is suggestion until the allocation pass lands.
[*.cs]
dotnet_diagnostic.CA1861.severity = suggestion
```

Local `.editorconfig` sections win over the shipped `.globalconfig`, so this is the supported override mechanism — the sample in `samples/ConsumerProof/` proves it.

### Step 5 (optional) — Activate the no-throw policy

MCQ002/MCQ003 are **inactive until you supply an allowlist file**. To turn the policy on:

1. Create e.g. `NoThrowAllowlist.codequality.txt` (even a comment-only file activates the policy with zero exceptions — useful as a ratchet).
2. Reference it from projects whose `src/` tree it governs:

   ```xml
   <ItemGroup>
     <AdditionalFiles Include="NoThrowAllowlist.codequality.txt" />
   </ItemGroup>
   ```

3. Add one reviewed boundary per line, with a reason:

   ```text
   # pathFragment|Kind|Reason
   src/MyApp/Program.cs|Throw|Startup fails fast without required config.
   src/MyApp/Adapters/|Throw|Adapters translate SDK exceptions at the edge.
   ```

Matching is case-insensitive and segment-aware; only files under a `src/` directory (excluding `src/tools/`) are analyzed. See the [analyzers reference](analyzers.md) for exact semantics.

### Per-project opt-out

To drop the package’s property defaults and shipped `.globalconfig` for one project, set this in **your** `Directory.Build.props` (a `.csproj` body setting is evaluated too late — package props import first) or pass it on the command line:

```xml
<MauragasCodeQualityDisabled>true</MauragasCodeQualityDisabled>
```

```bash
dotnet build -p:MauragasCodeQualityDisabled=true
```

Note the boundary of this hatch: analyzer *assemblies* still flow through restore. To silence a specific rule, set its severity in `.editorconfig` instead.

### Consumer-owned extras the package deliberately omits

- **`LoggerParameterTypes.txt`** (Meziantou MA0124 log-field catalog) is your domain data. Supply your own as `AdditionalFiles`; shipping a starter copy would duplicate entries (MA0126).
- **`.editorconfig`** (above) — formatting/naming is consumer-owned by design.

## Track 2: synced assets

Track 2 delivers what a package cannot: Kilo skills and instructions, the generic Markdown formatter, the coverage checker, and reusable workflow templates (`shared/workflows/*.yml`). Copy `shared/templates/.markdownlint.json` to your repo root so the docs-and-lint gate accepts formatter-unwrapped lines (MD013 `line_length` 2000); adjust it to your repo's policy if you wrap prose differently.

```bash
# Clone this repo, install the sync CLI once, then sync into your repo at a pinned tag:
./scripts/sync-code-quality/install.sh
sync-code-quality --source /path/to/code-quality-clone \
    --dest /path/to/consumer --ref v0.1.0

# Later, verify you still match the pinned ref:
sync-code-quality --source /path/to/code-quality-clone \
    --dest /path/to/consumer --ref v0.1.0 --check
```

Omitting `--dest` targets the global Kilo config directory (`~/.config/kilo`, with the leading `.kilo/` stripped so skills land at `~/.config/kilo/skills/…`) — that refreshes the maintainer's own installation. Global mode syncs only `AGENTS.md` and `.kilo/**` assets; consumer tooling (`scripts/`, `workflows/`, …) requires an explicit `--dest`. Consumer syncs pass `--dest` explicitly, as above.

What sync guarantees:

- **Pinned content.** With an explicit `--ref` (or a resolved `v*` tag) against a git source, unreadable refs are a hard error — sync never silently falls back to working-tree files while claiming a pin.
- **Conflict safety.** A destination file that differs from the lock file counts as locally modified; sync refuses to overwrite it (exit 2) unless `--force` is given.
- **A lock file.** `.code-quality.lock` records the ref, source SHA, and per-file SHA-256 hashes.

```mermaid
flowchart TD
    A["Read manifest<br/>shared/sync-manifest.txt"] --> B["Read each file<br/>from pinned git ref"]
    B --> C{"Destination<br/>locally modified?"}
    C -->|"yes, and no --force"| D["Refuse: exit 2<br/>list the files"]
    C -->|"no"| E["Write files atomically<br/>inside dest root"]
    E --> F["Update .code-quality.lock<br/>ref + SHA-256 hashes"]
    D --> G["Edit, commit, or<br/>re-run with --force"]
```

Upgrading means re-running sync at a newer tag and reviewing the diff as a normal PR. Files removed from the manifest are reported as orphans and left untouched — delete them manually if they are truly obsolete. Full flag and exit-code reference: [Python tools](python-tools.md).

## Verifying your adoption

- [ ] `dotnet build` succeeds with zero warnings under
      `TreatWarningsAsErrors=true` (or only your documented
      demotions remain).
- [ ] A deliberate throw under `src/` fails the build *only
      after* step 5 — if it doesn’t, either the allowlist file
      is not referenced as `AdditionalFiles` or the file is not
      under `src/` (see [Troubleshooting](troubleshooting.md)).
- [ ] `dotnet format` runs clean against your `.editorconfig`.
- [ ] Track 2: `--check` passes at your pinned ref.

## Versioning and upgrades

Both packages version together, derived from the release tag. Upgrade by bumping the package version (Track 1) and re-running sync at the new tag (Track 2), then fixing any new diagnostics by rule ID as in step 4. Severity changes that break builds are major changes; see the [maintainer guide](maintainer-guide.md) for the full policy.
