# Python tools reference

All tooling is dependency-free Python 3.10+ (3.12 in CI). This page is the flag/exit-code reference for the scripts shipped from `shared/scripts/` and maintained in `scripts/` (including the specialized formatter in `scripts/format-markdown/`, the `.editorconfig` installer in `scripts/init-editorconfig/`, and the sync tool in `scripts/sync-code-quality/`).

## Tool catalog

| Tool                         | Source path                                                  | Runs in consumers? | Purpose                                   |
| ---------------------------- | ------------------------------------------------------------ | ------------------ | ----------------------------------------- |
| `sync-code-quality` (CLI)    | `scripts/sync-code-quality/` (pip-installable CLI)           | Installed manually | Track 2 pinned sync with lock file        |
| `init-editorconfig` (CLI)    | `scripts/init-editorconfig/` (pip-installable CLI)           | Installed manually | One-time `.editorconfig` template install |
| `format-md.py` (generic)     | `shared/scripts/` → synced to `scripts/format-md.py`         | Yes                | Generic Markdown formatting + lint        |
| `format-md.py` (specialized) | `scripts/format-markdown/` (pip-installable `format-md` CLI) | Installed manually | Learning-repo Q&A/DP-420 formatter        |
| `check-coverage-summary.py`  | `shared/scripts/quality/` → synced                           | Yes (via workflow) | Coverage policy gate                      |
| `kilo_squad.py`              | `shared/scripts/agent/` → synced                             | Yes                | Validate Kilo `.kilo/` surfaces           |

## sync-code-quality

Installable as the `sync-code-quality` CLI (`./scripts/sync-code-quality/install.sh` from a code-quality clone); the legacy shim `python3 scripts/sync-code-quality/sync-code-quality.py` keeps working from a clone.

```bash
sync-code-quality [--ref TAG_OR_SHA] [--source PATH]
                  [--dest PATH] [--check | --dry-run] [--force]
```

| Flag        | Meaning                                                                                                                                 |
| ----------- | --------------------------------------------------------------------------------------------------------------------------------------- |
| `--ref`     | Tag/SHA to sync from. Default: latest `v*` tag, else `HEAD`. An explicit ref against a git source is a pin: unreadable ref = hard error |
| `--source`  | Source repo root (default: auto-detect from a clone layout; required for the installed CLI)                                             |
| `--dest`    | Consumer root (default: `~/.config/kilo`, `AGENTS.md` + `.kilo/**` only)                                                                |
| `--check`   | Verify dest matches source; write nothing; exit 1 on drift                                                                              |
| `--dry-run` | Print planned copies; write nothing                                                                                                     |
| `--force`   | Overwrite locally modified files (cannot combine with `--check`/`--dry-run`)                                                            |

Exit codes: `0` success/check-pass, `1` drift under `--check`, `2` refused (local modifications, bad ref, unsafe manifest, escaping destination).

Safety properties: manifest entries must be relative POSIX paths (no `..`, no backslashes); destinations resolving outside the dest root (including through symlinks) are refused; writes are atomic. Previously synced files that left the manifest are reported as orphans and never deleted.

## init-editorconfig

Installable as the `init-editorconfig` CLI (`./scripts/init-editorconfig/install.sh` from a code-quality clone); the legacy shim `python3 scripts/init-editorconfig/init-editorconfig.py` keeps working from a clone.

```bash
init-editorconfig [--source PATH] [--dest PATH] [--check | --dry-run]
```

Installs `shared/templates/.editorconfig` only when no `.editorconfig` exists at the destination (exclusive create; an existing file is never overwritten). Without `--source`, a clone layout is auto-detected above the executable; the installed CLI otherwise uses the template copy packaged with it, which a test keeps identical to `shared/templates/.editorconfig`. `--check` reports whether the installed file still matches the template (exit 1 when missing/different — consumer edits are expected to differ). `--dry-run` prints what would happen. Unwritable destinations are a clean one-line error (exit 1), never a traceback.

## The two format-md.py formatters

Both fix table alignment with code-span/escape/link-aware pipe splitting and shared fence parsing (marker char + length, no info string on the closing fence). They differ in pipeline:

```mermaid
flowchart TD
    subgraph Generic["Generic (synced to consumers)"]
        G1["whitespace-only lines"] --> G2["unwrap paragraphs<br/>preserve hard breaks"]
        G2 --> G3["Mermaid label cleanup"]
        G3 --> G4["align tables"]
        G4 --> G5["markdownlint --fix"]
        G5 --> G6["markdownlint check<br/>exit code propagates"]
        G3 -.-> W["warn: boxed ASCII diagrams<br/>should become Mermaid"]
    end
    subgraph Special["Specialized (scripts/format-markdown/)"]
        S1["generic whitespace/table fixes"] --> S2["learning structure<br/>+ Q&A normalization"]
        S2 --> S3["DP-420 anchors<br/>(warnings, not aborts)"]
        S3 --> S4["markdownlint --fix + check"]
        S4 --> S5["learning structure validation<br/>fails the run"]
    end
```

Generic usage (in a consumer after sync):

```bash
python3 scripts/format-md.py                 # whole repo
python3 scripts/format-md.py docs/guide.md   # specific files
```

Repo-wide runs exclude `.git`, `node_modules`, `bin`, `obj`, `.venv`, and paths listed under `formatMdExcludePaths` in an optional `.code-quality.json`. Missing `markdownlint` is an error (exit 1), matching CI behavior.

The specialized formatter is installable as the `format-md` CLI (`./scripts/format-markdown/install.sh` from a code-quality clone; implementation in `scripts/format-markdown/format_md.py`, legacy path `scripts/format-markdown/format-md.py` kept as a shim) and has its own tests; use it only for the learning repository it was built for. Run it with the working directory inside the target repository. DP-420 split validation there reports mismatches as warnings so partial drafts do not abort a run, while strict learning-structure validation still fails it. The `markdown-formatting` skill and the agent instructions require running `format-md` on every touched `.md` file, with the synced generic formatter as the Track 2 consumer exception.

## check-coverage-summary.py

```bash
python3 scripts/quality/check-coverage-summary.py \
    --summary coverage-report/Summary.json \
    --policy scripts/quality/coverage-policy.json
```

- Input is a ReportGenerator **`Summary.json`** only. Convert Cobertura/OpenCover XML upstream first.
- Policy (`coverage-policy.json`): `overall` floors plus optional per-assembly floors. Overall floors **gate** (violations) unless the policy sets `"overallIsGate": false`.
- Exit codes: `0` pass, `1` policy violations, `2` unreadable or malformed input (one-line error on stderr).

The reusable `coverage-gate` workflow wraps this checker; the caller produces `Summary.json` first.

## kilo_squad.py

Validates `.kilo/` surfaces (agents, commands, skills) and fails when legacy Copilot surfaces reappear under `.github/` (`.github/README.md` is legitimate and not flagged).

```bash
python3 scripts/agent/kilo_squad.py [--repo-root PATH]
                                    [--approved-agents a,b,c]
# or: KILO_SQUAD_APPROVED_AGENTS=a,b,c python3 scripts/agent/kilo_squad.py
```

Works from both layouts: synced consumers (`<root>/scripts/agent/`, surfaces in `<root>/.kilo/`) and this source repo (`shared/scripts/agent/`, surfaces in `shared/.kilo/`). A global-only consumer with no local `.kilo/` surfaces falls back to the global Kilo config (`~/.config/kilo/skills`, overridable via `KILO_GLOBAL_CONFIG_DIR`) instead of failing on a missing local skills directory. Commands may omit `agent:` frontmatter (they inherit the session agent); only a present-but-unapproved target is flagged. Custom agent rosters are supported via `--approved-agents` or the `KILO_SQUAD_APPROVED_AGENTS` environment variable.
