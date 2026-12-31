#!/usr/bin/env bash
# Install or update all code-quality CLIs from this clone in one run.
#
# Tools (each has its own idempotent install.sh next to its pyproject.toml):
#   format-md          scripts/format-markdown/install.sh
#   init-editorconfig  scripts/init-editorconfig/install.sh
#   sync-code-quality  scripts/sync-code-quality/install.sh
#
# Behavior:
#   1. Verify first: Python >= 3.10, an installer (pipx or pip), and every
#      tool's install.sh + pyproject.toml. All problems are reported and
#      the script exits 1 before installing anything.
#   2. Install or update: run each tool's install.sh. Missing commands are
#      installed; present commands are force-reinstalled from this clone,
#      so rerunning after `git pull` updates them.
#   3. Verify after: every command must be resolvable afterwards.
#
# Safe to rerun (idempotent): every step is a force-reinstall.
#
# Usage:
#   ./setup.sh            verify, then install/update all tools
#   ./setup.sh --check    verify only; report installed/missing; exit 1 if any missing
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

TOOL_DIRS=(
    "scripts/format-markdown"
    "scripts/init-editorconfig"
    "scripts/sync-code-quality"
)
TOOL_CMDS=(
    "format-md"
    "init-editorconfig"
    "sync-code-quality"
)

CHECK_ONLY=0
for arg in "$@"; do
    case "$arg" in
        --check)
            CHECK_ONLY=1
            ;;
        -h|--help)
            printf 'Usage: %s [--check]\n' "$0"
            printf 'Without --check: verify prerequisites, then install or update all CLIs.\n'
            printf 'With --check: verify prerequisites and report installed/missing only.\n'
            exit 0
            ;;
        *)
            printf 'setup.sh: error: unknown argument: %s (expected --check or --help)\n' "$arg" >&2
            exit 1
            ;;
    esac
done

die() {
    printf 'setup.sh: error: %s\n' "$*" >&2
    exit 1
}

verify_prerequisites() {
    local problems=()
    local i dir

    if ! command -v python3 >/dev/null 2>&1; then
        problems+=("python3 not found; install Python 3.10 or newer first.")
    elif ! python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)'; then
        problems+=("Python 3.10 or newer is required; found: $(python3 --version 2>&1).")
    fi

    if ! command -v pipx >/dev/null 2>&1 && ! python3 -m pip --version >/dev/null 2>&1; then
        problems+=("pipx not found and 'python3 -m pip' unavailable; install pipx or pip first.")
    fi

    for i in "${!TOOL_DIRS[@]}"; do
        dir="${TOOL_DIRS[$i]}"
        [ -f "$SCRIPT_DIR/$dir/install.sh" ] || problems+=("missing installer: $dir/install.sh")
        [ -f "$SCRIPT_DIR/$dir/pyproject.toml" ] || problems+=("missing project file: $dir/pyproject.toml")
    done

    if [ "${#problems[@]}" -gt 0 ]; then
        printf 'setup.sh: prerequisite check failed:\n' >&2
        for problem in "${problems[@]}"; do
            printf '  - %s\n' "$problem" >&2
        done
        exit 1
    fi
    printf 'setup.sh: prerequisites OK (Python %s; installer: %s)\n' \
        "$(python3 --version 2>&1 | awk '{print $2}')" \
        "$(command -v pipx >/dev/null 2>&1 && printf 'pipx' || printf 'pip --user')"
}

report_status() {
    local missing=0
    local i cmd

    for i in "${!TOOL_CMDS[@]}"; do
        cmd="${TOOL_CMDS[$i]}"
        if command -v "$cmd" >/dev/null 2>&1; then
            printf '  installed: %s (%s)\n' "$cmd" "$(command -v "$cmd")"
        else
            printf '  missing:   %s\n' "$cmd"
            missing=1
        fi
    done
    return "$missing"
}

verify_prerequisites

if [ "$CHECK_ONLY" -eq 1 ]; then
    printf 'setup.sh: checking installed commands:\n'
    if report_status; then
        printf 'setup.sh: all tools installed.\n'
        exit 0
    fi
    printf 'setup.sh: some tools are missing; run ./setup.sh to install or update them.\n' >&2
    exit 1
fi

for i in "${!TOOL_DIRS[@]}"; do
    dir="${TOOL_DIRS[$i]}"
    cmd="${TOOL_CMDS[$i]}"
    if command -v "$cmd" >/dev/null 2>&1; then
        printf 'setup.sh: updating %s ...\n' "$cmd"
    else
        printf 'setup.sh: installing %s ...\n' "$cmd"
    fi
    bash "$SCRIPT_DIR/$dir/install.sh"
done

printf 'setup.sh: verifying installed commands:\n'
missing_commands=()
for i in "${!TOOL_CMDS[@]}"; do
    cmd="${TOOL_CMDS[$i]}"
    if command -v "$cmd" >/dev/null 2>&1; then
        printf '  installed: %s (%s)\n' "$cmd" "$(command -v "$cmd")"
    elif [ -x "$HOME/.local/bin/$cmd" ]; then
        printf '  installed: %s (%s, not on PATH in this shell; open a new shell or run `pipx ensurepath`)\n' "$cmd" "$HOME/.local/bin/$cmd"
    else
        printf '  missing:   %s\n' "$cmd"
        missing_commands+=("$cmd")
    fi
done

if [ "${#missing_commands[@]}" -gt 0 ]; then
    die "commands not resolvable after install: ${missing_commands[*]}"
fi

printf 'setup.sh: done. All tools installed or updated.\n'
