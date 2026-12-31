---
name: verify-before-fix
description: >-
  Triage a bug by reproducing it, forming a root-cause
  hypothesis, and defining verification before implementation
  starts. Use when a bug report, symptom, or error needs
  diagnosis before any code change, or when the fix would
  otherwise be guesswork.
---

# Verify before fix

Do not jump straight to code edits. Produce evidence first, then implement the smallest fix the evidence supports.

Given the issue:

1. Locate the most likely files, tests, docs, and commands involved.
2. Identify existing verification assets: failing tests, logs/error output, reproducible steps, current manual behavior on the affected environment/hardware, and installation/usage documentation.
3. Reproduce or gather concrete failing evidence. For environment-dependent behavior (specific session, hardware, device, or runtime), manually verify the current behavior in that environment before implementing.
4. Produce a short investigation brief before implementation:
   - Reproduction (exact steps/commands and observed result)
   - Existing safeguards or missing coverage
   - Root-cause hypothesis (and alternatives ruled out)
   - Expected recovery behavior after the fix
   - Proposed failing test or manual proof
   - Minimal fix plan
5. If important evidence is missing, gather it from the repo/runtime first, or ask for the smallest clarifying detail. Do not guess a root cause, configuration key, or API shape.
6. Only after the brief is complete should implementation begin (use the `tdd-change` skill for the fix loop).
7. When implementation proceeds, rerun the relevant verification and summarize before-and-after behavior.

## Non-negotiables

- Root-cause analysis beats symptom patching.
- Code changes need either a failing automated test first or a clearly documented manual failing case.
- Environment-dependent behavior needs manual before-change verification in that environment when feasible.
- Do not claim the bug is fixed without rerunning the relevant test or manual repro.
