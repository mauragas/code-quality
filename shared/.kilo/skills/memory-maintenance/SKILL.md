---
name: memory-maintenance
description: "Compact and promote local persona memory into shared repo guidance. Use when: a persona has gathered durable lessons that should stay local, be compacted, or be promoted into a skill, instruction, or policy file."
---

# Memory maintenance skill

Use this skill to keep local memory short, durable, and useful while preserving the repository's local, uncommitted model.

## Memory scopes

- Repo scope: durable repository facts, verified workflows, and recurring conventions.
- Persona scope: working preferences and lessons that apply across tasks for one persona.
- Session scope: short-lived task context that should be cleared once the work is complete.

## File template

Each memory file should follow a compact template with four sections:

- Durable facts: stable repo truths, conventions, or patterns worth reusing.
- Verified commands / workarounds: commands, flags, or workarounds that were actually validated.
- Risks / constraints: known caveats, environment limits, or assumptions that may affect future work.
- Retirement notes: when an entry is stale, superseded, or should be removed.

## Rules

- Keep each memory file small and easy to review.
- Prefer a few precise bullets over long prose.
- Review notes regularly and prune stale, redundant, or superseded entries.
- Do not store secrets, credentials, or sensitive customer data.
- Promote only patterns that are broadly useful to the repository.

## Workflow

1. Read the relevant memory file (or create it if it does not exist).
2. Add or revise entries using the compact template.
3. Remove stale details and compress repeated notes.
4. Decide whether the lesson belongs in local memory, a shared instruction, or a shared skill.
5. If it belongs in shared guidance, add or update the matching repo customization file.
6. Treat the memory file as required context for the next session instead of leaving it dormant.

## Promotion targets

- Shared policy -> [AGENTS.md](../../../AGENTS.md)
- File-scoped guidance -> [.kilo/rules/instructions/](../../rules/instructions)
- Repeatable workflow guidance -> [.kilo/skills/](..)
