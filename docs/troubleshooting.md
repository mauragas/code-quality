# Troubleshooting

Symptoms first, cause second, fix third. For behavior details
behind these answers see the [consumer
guide](consumer-guide.md) and [architecture](architecture.md).

## The MCQ rules never fire

- **Old compiler host.** The analyzers need Roslyn 5.12+
  (.NET 11 SDK / current Visual Studio). Older hosts skip them
  silently — no error, no diagnostics.
- **MCQ002/MCQ003 silent is expected until opted in.** They are
  inactive until a `*.codequality.txt` allowlist file is supplied
  as `AdditionalFiles`. No file, no policy.
- **File not under `src/`.** The no-throw policy only analyzes
  files under a `src/` directory (excluding `src/tools/`).

## My package default or severity did not apply

- **Property set in the wrong file.** Consumer
  `Directory.Build.props` is evaluated before package props, so
  posture set there wins. The same setting in a `.csproj` body
  is evaluated *after* package props and loses — this includes
  `<MauragasCodeQualityDisabled>true</MauragasCodeQualityDisabled>`.
  Move it to `Directory.Build.props` or pass `-p:`.
- **Severity set in the wrong file.** Shipped severities live in
  the package `.globalconfig`; your `.editorconfig` sections win
  over it. If your severity “did nothing”, check for a later or
  more specific section overriding it (last matching section
  wins per property), and check the rule ID spelling.
- **`IDE0005` behaves oddly.** It requires
  `GenerateDocumentationFile=true`, which must be consumer-set
  in `Directory.Build.props`.
- **Whole-package opt-out still reports diagnostics.** The hatch
  disables property defaults and the shipped `.globalconfig`
  only; analyzer assemblies still flow. Silence rules by
  severity in `.editorconfig`.

## Restore cannot find Mauragas.CodeQuality.Build (NU1101/NU1100)

- **Local feed not populated.** Until versions are on nuget.org,
  pack both projects into the feed the sample’s `nuget.config`
  points at (`local-feed/`), then build. See
  [samples/README](../samples/README.md).
- **Stale global cache.** Clear
  `~/.nuget/packages/mauragas.codequality.*` when switching
  between feeds; a cached copy can mask a missing local package.
- **Backslash paths in `nuget.config`.** On Linux,
  `..\..\local-feed` is a literal directory name, not a relative
  path. Use forward slashes (`../../local-feed`) — they work on
  Windows too.
- **Source mapping too clever.** Overlapping patterns across
  sources make NuGet consider *no* source for the package. Pin
  `Mauragas.*` to the local feed and leave other packages
  unmapped to nuget.org.

## MCQ001 code fix is missing or partial

- **Barrier member involved.** Fields, nested types,
  destructors, static constructors, expression-bodied members,
  and `//`/`/* */`-commented members do not move. The fix
  reorders movable runs around them; move barriers (or remove
  the comment) manually, then re-run the fix.
- **Skipped type.** Partial/generated types, member-list
  preprocessor directives, and explicit interface
  implementations get no fix. Manual reorder is required.
- Documentation comments are preserved by the fix — if a `///`
  block disappeared, rebuild and check you are on the current
  package version.

## Sync refuses to run (exit 2)

- **Locally modified synced file.** Sync never overwrites your
  edits. Commit/stash them, or re-run with `--force` to accept
  the upstream version.
- **Pinned ref unreadable.** With `--ref` (or a resolved tag),
  sync hard-errors instead of silently using working-tree files.
  Check the tag exists and you have a full clone
  (`git fetch --tags`).
- **Orphaned files reported.** A file left the manifest; it is
  intentionally left in place. Delete it manually if obsolete.
- **Symlinked destination.** Writes through symlinks escaping
  the dest root are refused. Replace the symlink with a real
  file or point `--dest` at the real tree.

## Formatter or docs lint behaves oddly

- **`docs-and-lint` fails after formatting.** The workflow now
  fails when the formatter changes files: run
  `python3 scripts/format-md.py` locally and commit the result.
- **Tables with pipes in code spans/links.** Current formatters
  are pipe-aware (code spans, `\|`, `[text](url)`); if output
  still splits a cell, escape the pipe (`\|`) — unescaped pipes
  in link text are ambiguous in GitHub tables.
- **Which formatter?** Consumers use the synced generic
  `scripts/format-md.py`. `format-markdown/format-md.py` is the
  maintainer’s specialized learning formatter — using it in a
  generic repo will enforce learning/Q&A structure you do not
  have. See [Python tools](python-tools.md).

## Coverage gate fails at 0% (or passes unexpectedly)

- **0% failing is correct:** overall floors gate by default.
  Lower them in `coverage-policy.json` or set
  `"overallIsGate": false` for informational mode.
- **Input format.** The checker accepts ReportGenerator
  `Summary.json` only — convert Cobertura/OpenCover upstream.
  Exit 2 means unreadable/malformed input; exit 1 means real
  policy violations (listed on stdout).

## Still stuck?

1. Reproduce with the sample: pack to `local-feed` and build
   `samples/ConsumerProof/` — if the sample works, the issue is
   in your repo’s configuration (props placement, sections,
   feed), not the package.
2. Check the precedence order in
   [Architecture](architecture.md#precedence-summary): consumer
   props > package props; consumer `.editorconfig` >
   package `.globalconfig`.
3. Compare against the sample’s `Directory.Build.props`,
   `.editorconfig`, and `nuget.config` — they are the reference
   consumer configuration.
