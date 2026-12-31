# init-editorconfig

Installs the thin consumer `.editorconfig` template (`shared/templates/.editorconfig` in the code-quality repository) into a target repository root.

The installer writes `.editorconfig` only when no such file exists at the destination. An existing file is never overwritten. After installation the file is consumer-owned: local severity overrides (`dotnet_diagnostic.*.severity`) and path-specific sections are safe, and later edits are not overwritten by sync.

## Install

Install the CLI once, from the repository root of a code-quality clone:

```bash
./scripts/init-editorconfig/install.sh
```

`install.sh` prefers `pipx install --force` for an isolated application install and falls back to `python3 -m pip install --user --upgrade`. It is safe to rerun.

## Usage

```bash
init-editorconfig [--source PATH] [--dest PATH] [--check | --dry-run]
```

- `--source PATH`: source repository root. Default: auto-detect the repository layout above the executable, else use the template copy packaged with the installed CLI.
- `--dest PATH`: consumer repository root that receives `.editorconfig`. Default: current directory.
- `--check`: verify the destination `.editorconfig` matches the template; write nothing; exit 1 when missing or different (consumer edits after install will differ).
- `--dry-run`: report what would be installed; write nothing.

Typical use:

```bash
init-editorconfig --dest /path/to/consumer
```

The legacy script path keeps working with the same arguments (`python3 scripts/init-editorconfig/init-editorconfig.py ...`); it loads the `init_editorconfig` package in this folder. Copying `shared/templates/.editorconfig` directly is equivalent.
