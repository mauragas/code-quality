---
name: code-quality-sync
description: >-
  Sync Track 2 shared assets (Kilo skills, instructions,
  scripts, workflow templates) pinned by tag with
  the sync-code-quality CLI: consumer adoption and
  upgrades, the bare-run global-config default, lock-file
  conflict safety, and the maintainer checklist for changing
  shared/. Use whenever syncing, verifying (--check),
  upgrading, or editing shared assets in either repo.
---

# Code-quality sync — Track 2 pinned assets

Use this when delivering or refreshing the synced assets under `shared/` (skills, instructions, `format-md.py`, coverage checker, workflow templates). The manifest (`shared/sync-manifest.txt`) is the contract: only listed paths sync, and destination paths mirror the `shared/` layout (`shared/.kilo/skills/x/SKILL.md` → `<dest>/.kilo/skills/x/SKILL.md`).

## Consumer flow

```bash
# Install once from a clone, then sync into a consumer repo at a pinned tag:
./scripts/sync-code-quality/install.sh
sync-code-quality --source /path/to/code-quality-clone \
    --dest /path/to/consumer --ref v0.1.0

# Verify the consumer still matches the pin:
sync-code-quality --source /path/to/code-quality-clone \
    --dest /path/to/consumer --ref v0.1.0 --check
```

Guarantees:

- **Pinned content.** With an explicit `--ref` (or a resolved `v*` tag) against a git source, an unreadable ref is a hard error — sync never silently falls back to working-tree files while claiming a pin.
- **Conflict safety.** `.code-quality.lock` records the ref, source SHA, and per-file SHA-256 hashes. A destination file differing from its lock entry is a local modification: sync refuses to overwrite it (exit 2, files listed) unless `--force` is given. Never edit synced copies casually.
- **Contained atomic writes.** Destinations resolving outside the dest root (including through symlinks) are refused.
- **Orphans are left in place.** Files removed from the manifest are reported and never deleted; delete manually if obsolete.
- Exit codes: `0` success/check-pass, `1` drift under `--check`, `2` refused (local modifications, bad ref, unsafe manifest entry).

## Bare-run default: global Kilo config

Omitting `--dest` updates the global Kilo config directory (`~/.config/kilo`) instead of the caller's CWD, stripping the leading `.kilo/` segment so skills land at `~/.config/kilo/skills/…` where Kilo discovers them. Global mode syncs only `AGENTS.md` and `.kilo/**` assets — consumer tooling (`scripts/`, `workflows/`, …) belongs in consumer repos via explicit `--dest`. That refreshes the maintainer's own installation. Consumers syncing into their repo always pass `--dest` explicitly. An explicit `--dest ~/.config/kilo` keeps consumer semantics (full `.kilo/` nesting, full manifest); only the omitted-`--dest` default uses global mode.

## Upgrading a consumer

Re-run sync at a newer tag and review the diff as a normal PR. Bump the Track 1 NuGet packages (`dotnet-nuget-usage` skill) at the same time — both tracks version together from the release tag. A locally modified synced file blocks the upgrade until it is committed, reverted, or overwritten with `--force`.

## Maintainer flow (changing shared assets)

1. Edit the file under `shared/`. If the file is new, add its `shared/`-relative POSIX path to `shared/sync-manifest.txt`.
2. Cover the sync behavior in `scripts/sync-code-quality/tests/test_sync_code_quality.py` and run it: `python3 -m unittest discover -s scripts/sync-code-quality/tests`.
3. Format/lint touched Markdown (`markdown-formatting` skill), then sync into a scratch consumer and `--check` it before tagging.
4. Files not in the manifest never reach consumers; the `shared/` tree itself is inert — skills become active only after sync into a root that has a `.kilo/` surface (or the global config dir via the bare-run default).

## Verify

- `--check` passes at the pinned ref in the consumer.
- `git status` in the consumer shows only the intended synced paths plus `.code-quality.lock`.
