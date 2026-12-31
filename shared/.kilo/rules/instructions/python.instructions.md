---
description: "Verification-first guidance for Python utilities: reproducible failures, small helpers, and careful dependency choices."
applyTo: "**/*.py"
---

# Python script guidelines

> Generalized from the mauragas.github.io Copilot instruction file of the same name. When that surface changes, re-generalize here deliberately — the two copies are maintained separately afterwards.

## Workflow

- Reproduce the bug or capture the failing input and output before changing Python code.
- Prefer root-cause fixes over output-only patches.
- When no automated tests exist yet, separate the reproducible failing case from the implementation change and document the manual verification command.

## Code structure

- Prefer small, composable helpers for parsing, transformation, protocol packing, and validation logic.
- Extract pure logic from hardware, filesystem, network, or subprocess code when that makes the behavior easier to reason about and verify.
- Preserve the existing CLI contract, exit semantics, and help text unless the task explicitly requires changing them.

## Dependencies and safety

- Prefer the standard library unless the repository already depends on an optional external package for that code path.
- Do not add a new dependency without a clear project-specific need.
- Validate inputs and surface actionable error messages instead of silently swallowing failures.
- For hardware-dependent scripts, keep transport-specific code separate from pure protocol or formatting logic whenever practical.

## Verification

- Add or update tests when a practical harness exists.
- Otherwise, state the exact manual verification command, the expected outcome, and the observed outcome after the change.
