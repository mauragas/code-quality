---
name: research-before-building
description: >-
  Research existing open-source approaches before implementing
  unfamiliar features, integrations, or libraries: search,
  compare at least two viable candidates against the repo's
  constraints, and record why the winner wins. Use when the
  first implementation would otherwise be written from
  scratch for an unfamiliar area.
---

# Research before building

For unfamiliar features, integrations, or libraries, do not write the first implementation from scratch.

1. **Search first.** Look for existing open-source projects, libraries, and documented patterns that solve the problem.
2. **Compare at least two viable approaches** on the constraints that actually decide the outcome in this repo: fit with the existing architecture and boundaries, licensing, maintenance activity, dependency weight, and the verification path available here. Add repo-specific constraints from the target repo's instructions (for example tenancy, event-sourcing, or platform fit) to this list.
3. **Record the decision** — candidates compared, the constraint that decided it, and why the winner wins — in the plan, the PR description, or a short note beside the implementation, so the decision stays reviewable.
4. **Prefer adapting** a proven open-source approach over inventing a new local convention.
5. **When nothing suitable exists**, state that finding explicitly (what was searched, why each candidate lost) before building from scratch.
