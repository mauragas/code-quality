#!/usr/bin/env python3
"""Validate the Kilo Code specialist surfaces under ``.kilo/`` in any repo.

Generic validator: it checks the surfaces that are present (agents under
``.kilo/agent/``, commands under ``.kilo/command/``, skills under
``.kilo/skills/``) structurally, and fails when legacy Copilot surfaces
reappear under ``.github/``. It does not require one product's command,
skill, or instruction names, and it does not require policy files to carry
one product's wording. A repo with no local ``.kilo/`` surfaces (generic
assets live only in the global Kilo config, synced from the shared tree)
falls back to ``~/.config/kilo/skills`` (override with
``KILO_GLOBAL_CONFIG_DIR``) instead of failing on a missing local skills
directory.

Usage:
    python3 scripts/agent/kilo_squad.py [--repo-root PATH] [PATH]
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path


def find_default_repo_root() -> Path:
    """Locate the repository root for both layouts of this script.

    Synced layout (consumer): ``<root>/scripts/agent/kilo_squad.py`` with
    surfaces under ``<root>/.kilo/``. Source layout (this repo):
    ``<root>/shared/scripts/agent/kilo_squad.py`` with surfaces under
    ``<root>/shared/.kilo/``. Prefer the shared-layout ancestor, then a
    plain ``.kilo`` ancestor; fall back to ``parents[2]``.
    """
    script_dir = Path(__file__).resolve().parent
    ancestors = list(script_dir.parents)
    for ancestor in ancestors:
        if (ancestor / "shared" / ".kilo").is_dir():
            return ancestor
    for ancestor in ancestors:
        if (ancestor / ".kilo").is_dir():
            return ancestor
    return script_dir.parents[1] if len(script_dir.parents) > 1 else script_dir


REPO_ROOT = find_default_repo_root()
DEFAULT_ENTRYPOINT = "planner"

DEFAULT_APPROVED_SPECIALIST_AGENTS = [
    "developer",
    "architect",
    "planner",
    "researcher",
    "reviewer",
    "troubleshooter",
    "writer",
    "debugger",
    "tester",
]


def approved_specialist_agents() -> list[str]:
    """Return the approved-agent list, overridable via ``KILO_SQUAD_APPROVED_AGENTS``."""
    override = os.environ.get("KILO_SQUAD_APPROVED_AGENTS", "")
    if override.strip():
        return [name.strip() for name in override.split(",") if name.strip()]
    return list(DEFAULT_APPROVED_SPECIALIST_AGENTS)


APPROVED_SPECIALIST_AGENTS = approved_specialist_agents()

ROUTING = {
    "research": {"agent": "researcher"},
    "plan": {"agent": "planner"},
    "architecture": {"agent": "architect"},
    "implement": {"agent": "developer"},
    "review": {"agent": "reviewer"},
    "verify": {"agent": "tester"},
    "docs": {"agent": "writer"},
    "audit": {"agent": "reviewer"},
    "troubleshoot": {"agent": "troubleshooter"},
}

LEGACY_COPILOT_SURFACES = [
    ".github/copilot-instructions.md",
    ".github/copilot-squad.json",
    ".github/agents",
    ".github/prompts",
    ".github/instructions",
    ".github/skills",
    ".github/hooks",
    # Note: .github/README.md is a legitimate repo file, not a Copilot surface.
]


def read_frontmatter(path: Path) -> dict[str, str]:
    """Return simple ``key: value`` front matter entries from a markdown file."""
    # utf-8-sig tolerates a BOM; unquoted trailing comments (`mode: all # x`)
    # are stripped so equality checks are not defeated by them.
    text = path.read_text(encoding="utf-8-sig")
    if not text.startswith("---"):
        return {}
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}
    entries: dict[str, str] = {}
    for line in parts[1].splitlines():
        match = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if not match:
            continue
        key, raw_value = match.group(1), match.group(2).strip()
        if raw_value.startswith('"'):
            try:
                raw_value = json.loads(raw_value)
            except json.JSONDecodeError:
                raw_value = raw_value.strip('"')
        else:
            raw_value = raw_value.split(" #", 1)[0].strip()
        entries[key] = raw_value
    return entries


def global_kilo_root() -> Path | None:
    """Return the global Kilo config root when it carries a skills surface.

    ``KILO_GLOBAL_CONFIG_DIR`` overrides the default ``~/.config/kilo``
    (tests point it at a fake global tree). Returns ``None`` when no
    global skills directory exists, so validation keeps failing on a
    genuinely missing skills surface.
    """
    override = os.environ.get("KILO_GLOBAL_CONFIG_DIR", "")
    root = Path(override).expanduser() if override.strip() else Path.home() / ".config" / "kilo"
    return root if (root / "skills").is_dir() else None


def resolve_flow(intent: str) -> dict[str, str]:
    """Return the routing entry for an intent such as ``plan`` or ``verify``."""
    try:
        return dict(ROUTING[intent])
    except KeyError:
        raise ValueError(
            f"unknown intent {intent!r}; known intents: {', '.join(sorted(ROUTING))}") from None


def validate_repo(
    repo_root: Path,
    approved_agents: list[str] | None = None,
) -> list[str]:
    """Return structural issues found in the Kilo surfaces under ``repo_root``.

    ``approved_agents`` defaults to the configured list
    (``KILO_SQUAD_APPROVED_AGENTS`` or the built-in specialist roster);
    pass an explicit list to validate a repo with custom agents.
    """
    approved = approved_agents if approved_agents is not None else approved_specialist_agents()
    issues: list[str] = []

    for legacy in LEGACY_COPILOT_SURFACES:
        if (repo_root / legacy).exists():
            issues.append(f"legacy Copilot surface must not exist (converted to .kilo): {legacy}")

    # Surfaces live under <root>/.kilo in consumers and under
    # <root>/shared/.kilo in this source repo; support both layouts. A
    # global-only consumer has no local .kilo surfaces at all: fall back
    # to the global Kilo config directory (~/.config/kilo, overridable
    # via KILO_GLOBAL_CONFIG_DIR) rather than failing.
    kilo_root = repo_root / ".kilo"
    if not (kilo_root / "skills").is_dir() and (repo_root / "shared" / ".kilo" / "skills").is_dir():
        kilo_root = repo_root / "shared" / ".kilo"
    if not (kilo_root / "skills").is_dir():
        global_root = global_kilo_root()
        if global_root is not None:
            kilo_root = global_root
    try:
        kilo_label = kilo_root.relative_to(repo_root).as_posix()
    except ValueError:
        kilo_label = str(kilo_root)
    if kilo_root == repo_root / ".kilo":
        kilo_label = ".kilo"

    agent_dir = kilo_root / "agent"
    if agent_dir.exists():
        for agent_path in sorted(agent_dir.glob("*.md")):
            if agent_path.stem not in approved:
                issues.append(f"unapproved Kilo agent definition: {kilo_label}/agent/{agent_path.name}")
                continue
            frontmatter = read_frontmatter(agent_path)
            if frontmatter.get("mode") != "all":
                issues.append(f"Kilo agent '{agent_path.stem}' must set mode: all")
            if not frontmatter.get("description"):
                issues.append(f"Kilo agent '{agent_path.stem}' must declare a description")

    command_dir = kilo_root / "command"
    if command_dir.exists():
        for command_path in sorted(command_dir.glob("*.md")):
            frontmatter = read_frontmatter(command_path)
            targeted_agent = frontmatter.get("agent", "")
            # Commands may omit `agent:` (they inherit the session agent);
            # only a present-but-unapproved target is an issue.
            if targeted_agent and targeted_agent not in approved:
                issues.append(
                    f"Kilo command '{command_path.stem}' must target an approved "
                    f"specialist agent (found: {targeted_agent})")
            if not frontmatter.get("description"):
                issues.append(f"Kilo command '{command_path.stem}' must declare a description")

    skills_dir = kilo_root / "skills"
    if skills_dir.exists():
        for skill_dir in sorted(p for p in skills_dir.iterdir() if p.is_dir()):
            skill_path = skill_dir / "SKILL.md"
            if not skill_path.exists():
                issues.append(f"missing Kilo skill definition: {kilo_label}/skills/{skill_dir.name}/SKILL.md")
                continue
            frontmatter = read_frontmatter(skill_path)
            if frontmatter.get("name") != skill_dir.name:
                issues.append(f"Kilo skill '{skill_dir.name}' must declare name: {skill_dir.name}")
            if not frontmatter.get("description"):
                issues.append(f"Kilo skill '{skill_dir.name}' must declare a description")
    else:
        issues.append(f"missing Kilo skills directory: {kilo_label}/skills")

    return issues


def resolve_repo_root(candidate: Path | None) -> Path:
    if candidate is None:
        return REPO_ROOT
    resolved = candidate.resolve()
    start = resolved if resolved.is_dir() else resolved.parent
    for directory in (start, *start.parents):
        if (directory / "shared" / ".kilo").exists() or (directory / ".kilo").exists():
            return directory
    return resolved


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=None, help="repository root to validate")
    parser.add_argument("--approved-agents", default=None,
                        help="comma-separated approved agent names (default: KILO_SQUAD_APPROVED_AGENTS or built-in roster)")
    parser.add_argument("path", nargs="?", type=Path, default=None, help="optional path argument (repo root is resolved from it)")
    parsed = parser.parse_args(argv)

    repo_root = resolve_repo_root(parsed.repo_root or parsed.path)
    approved = (
        [name.strip() for name in parsed.approved_agents.split(",") if name.strip()]
        if parsed.approved_agents else None
    )
    issues = validate_repo(repo_root, approved_agents=approved)
    if issues:
        for issue in issues:
            print(issue, file=sys.stderr)
        return 1

    print(json.dumps({
        "default_entrypoint": DEFAULT_ENTRYPOINT,
        "approved_specialist_agents": APPROVED_SPECIALIST_AGENTS,
        "routing": ROUTING,
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
