---
name: tdd-change
description: >-
  Implement a code change with a strict red-green-refactor,
  verification-first workflow: failing proof first, smallest
  fix, rerun verification, honest report. Use for features,
  bug fixes, and regressions in any repo with an automated
  test path or a definable manual repro.
---

# TDD change — red, green, refactor, report

Given the user's request:

1. Identify the target files and the repo's verification path (its documented build/test commands) **before** editing.
2. For environment-dependent behavior, establish the manual before-change baseline in that environment first (see `verify-before-fix`).
3. Create failing proof:
   - Write or update a failing automated test whenever
     feasible (red).
   - If runtime-coupled code blocks testing, extract pure
     logic first so the failing behavior can be tested in
     isolation, then add the failing test.
   - If no automated harness is practical, capture an exact
     failing command, log, or manual repro before editing.
4. Implement the smallest change that turns the failing proof green. Keep responsibilities separated (UI, runtime, persistence, detection, recovery); preserve public contracts, settings keys, migrations, install behavior, and user-visible outputs unless the task explicitly changes them.
5. For runtime-coupled code, prefer recovery paths that adapt to environment/device/service changes over handling only the initial state.
6. Refactor only with the proof green; rerun verification after refactoring.
7. Rerun the relevant checks after the change (narrow first, then the repo's full relevant suite) and resolve every warning/error the change introduces. If formatting changes code after tests ran, re-run the affected tests on the formatted result.
8. Finish with a report stating:
   - the failing evidence observed first
   - the minimal change made
   - the verification that passed (exact commands/results)
   - any manual verification still required, stated plainly
   - gaps honestly (what was not verified and why)

## Non-negotiables

- Do not skip the failing test or failing case step when automation is feasible.
- Do not invent repository commands or workflows that do not exist; use the repo's documented ones.
- Do not claim success without rerunning the relevant verification on the final code.
- Never weaken, skip, or delete a test to make a run pass.
