---
name: mandatory-completion
description: >-
  The six-step completion standard for any change: deep
  investigation first, prove the change, test thoroughly,
  simplification review, refactor and re-test, report the
  evidence. Use for every code, docs, planning, review, or
  customization task before reporting work complete, and whenever
  deciding whether a change is actually done.
---

# Mandatory completion standard

Every agent applies this standard in its own lane before it reports work as complete. A specialist that does not edit product code still applies this standard to its evidence, plan, design, review, diagnosis, or documentation deliverable. Hand every unverified remainder to the named next specialist and report the remainder plainly. Never mark assumed, partial, or unchecked work as complete.

1. **Deep investigation first.** Read the repo's policy file, matching instructions, and matching skills. Trace affected code, callers, consumers, contracts, tests, and configuration; compare adjacent patterns. Rule out obvious alternative causes. State confirmed facts, open hypotheses, and evidence limits. Do not guess a root cause, a configuration key, or an API shape.
2. **Prove the change.** Start from a failing test, a deterministic reproduction, a build failure, or the smallest targeted validation that proves the behavior. For documentation, planning, research, or review work, use the smallest validation that proves the deliverable: a validator run, a link/reference check, a reproduced symptom, or direct source evidence.
3. **Test thoroughly.** Run the tests related to the change and every affected surface; for product-code changes also run the repo's full relevant suite before finishing. Test the changed surface manually in addition to automated tests. Fix every failure the change causes; never weaken, skip, or delete a test to make a run pass. A pre-existing failure must be proven pre-existing with evidence and reported plainly — never report that all tests pass when a relevant test fails, is skipped without a proven reason, or did not run.
4. **Simplification review.** After the tests pass, re-read the complete diff for overengineering: dead code, duplication, forwarding wrappers, speculative generality, unjustified new concepts, workaround branches. Name the simpler option for each finding (see the `coding-architecture-conventions` skill's simplicity gate).
5. **Refactor and re-test.** If the simplification review finds a material simplification, do the refactor and cleanup in the same change, then re-run related tests, affected-surface tests, the full suite where step 3 requires it, and the manual smoke test on the final code. Re-test after every simplification; repeat steps 4–5 until the review finds no material simplification and verification passes on the final code. Formatting applied after tests has the same rule: re-run affected tests on the formatted result.
6. **Report the evidence.** The finish summary states the investigation scope, the proof that defined the change, each test command and result, the manual check and its result, the simplification verdict, any refactor performed, and the re-test result after that refactor. Name every remainder that still lacks proof.

```mermaid
flowchart TD
    A["Deep investigation"] --> B["Prove the change"]
    B --> C["Run related, affected, and full tests plus manual smoke test"]
    C --> D{"All relevant tests pass?"}
    D -- "No" --> E["Fix the cause in scope, or prove a pre-existing failure"]
    E --> C
    D -- "Yes" --> F["Simplification review of the complete diff"]
    F --> G{"Material simplification found?"}
    G -- "Yes" --> H["Refactor and clean up in the same change"]
    H --> C
    G -- "No" --> I["Report evidence and remainders"]
```

Pair with `verify-before-fix` for diagnosis-first work and `tdd-change` for the red-green-refactor loop inside step 2.
