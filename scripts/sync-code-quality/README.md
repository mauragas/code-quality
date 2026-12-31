# sync-code-quality

Syncs pinned Track 2 shared assets (`shared/` in the code-quality repository: Kilo skills, instructions, the generic Markdown formatter, the coverage checker, and workflow templates) into a consumer repository. Each manifest entry is copied from `shared/<path>` to `<dest>/<path>`, and the synced content hashes are recorded in `<dest>/.code-quality.lock`.

A destination file that differs from the content recorded in the lock file counts as a local modification. Sync refuses to overwrite locally modified files (exit 2, listing them) unless `--force` is given. See `docs/python-tools.md` in the code-quality repository for the full flag and exit-code reference.

## Install

Install the CLI once, from the repository root of a code-quality clone:

```bash
./scripts/sync-code-quality/install.sh
```

`install.sh` prefers `pipx install --force` for an isolated application install and falls back to `python3 -m pip install --user --upgrade`. It is safe to rerun.

## Usage

```bash
sync-code-quality [--ref TAG_OR_SHA] [--source PATH] [--dest PATH] [--check | --dry-run] [--force]
```

- `--ref TAG_OR_SHA`: tag or SHA in the source repo (default: latest `v*` tag, else `HEAD`). An explicit ref against a git source is a pin: unreadable ref = hard error.
- `--source PATH`: source repository root. Default: auto-detect from a clone layout. The installed CLI has no clone layout, so pass `--source <clone>` explicitly there.
- `--dest PATH`: consumer repository root (default: the global Kilo config directory `~/.config/kilo`, `AGENTS.md` and `.kilo/**` assets only).
- `--check`: verify the destination matches the source; write nothing; exit 1 on drift.
- `--dry-run`: print the planned copies; write nothing.
- `--force`: overwrite locally modified destination files.

Typical use:

```bash
sync-code-quality --source /path/to/code-quality-clone \
    --dest /path/to/consumer --ref v0.1.0
```

Exit codes: `0` success/check-pass, `1` drift under `--check`, `2` refused (local modifications, bad ref, unsafe manifest, escaping destination).

The legacy script path keeps working with the same arguments (`python3 scripts/sync-code-quality/sync-code-quality.py ...`); it loads the implementation module `sync_code_quality.py` in this folder.
