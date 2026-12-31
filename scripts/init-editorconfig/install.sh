#!/usr/bin/env bash
# Install the init-editorconfig CLI from this directory.
#
# Prefers pipx (isolated application install, force-reinstalls if present).
# Falls back to `python3 -m pip install --user --upgrade`.
# Safe to rerun: both paths replace the previous installation.
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

die() {
    printf 'install.sh: error: %s\n' "$*" >&2
    exit 1
}

command -v python3 >/dev/null 2>&1 || die "python3 not found; install Python 3.10 or newer first."
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' \
    || die "Python 3.10 or newer is required; found: $(python3 --version 2>&1)."

if command -v pipx >/dev/null 2>&1; then
    printf 'install.sh: installing init-editorconfig with pipx from %s\n' "$SCRIPT_DIR"
    pipx install --force "$SCRIPT_DIR"
else
    printf 'install.sh: pipx not found; installing init-editorconfig with pip --user from %s\n' "$SCRIPT_DIR"
    python3 -m pip install --user --upgrade "$SCRIPT_DIR"
fi

if command -v init-editorconfig >/dev/null 2>&1; then
    printf 'install.sh: installed: %s\n' "$(command -v init-editorconfig)"
else
    printf 'install.sh: installed, but init-editorconfig is not on PATH in this shell; open a new shell or run `pipx ensurepath` if needed.\n'
fi
