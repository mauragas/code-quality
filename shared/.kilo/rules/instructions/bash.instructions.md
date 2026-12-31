---
description: "Bash safety, idempotence, and verification-first guidance for shell scripts and install flows."
applyTo: "**/*.sh"
---

# Bash script guidelines

> Generalized from the mauragas.github.io Copilot instruction file of the same name. When that surface changes, re-generalize here deliberately — the two copies are maintained separately afterwards.

## Baseline safety

- Use `#!/usr/bin/env bash` and `set -euo pipefail`.
- Quote variables and paths unless unquoted expansion is intentionally required.
- Use explicit checks around destructive or stateful operations such as `rm`, `mv`, `cp`, `ln`, `systemctl`, `gsettings`, and `sudo`-dependent steps.

## Change strategy

- Reproduce the failure or inspect the current control flow before patching a shell script.
- Prefer idempotent operations so rerunning the script does not corrupt user state or leave partial installs behind.
- Keep user-visible messages clear enough to explain what changed and why a failure happened.
- Preserve backup, restore, or upgrade behavior already implemented by the script unless the task explicitly changes that contract.

## Verification

- Record the manual verification path before editing when there is no automated test harness.
- After the change, rerun the relevant command sequence (`bash -n` at minimum, plus a safe functional run) and describe the exact result.
- Do not mark a shell-script change complete without describing the verification performed.
