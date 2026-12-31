---
name: explaining-with-diagrams
description: >-
  Include at least one faithful Mermaid diagram when
  explaining architecture, flows, lifecycles, root causes, or
  tradeoffs — in chat or in persisted Markdown. Use whenever
  an explanation would materially benefit from a diagram
  instead of prose alone; skip when it would add nothing.
---

# Explaining with diagrams

When the user asks an explanatory question, or the agent is explaining something — architecture, service/event flow, request lifecycle, plan or sequence of work, root cause, how a change works, tradeoffs, or routing/handoffs — include at least one Mermaid diagram alongside the prose. Do not rely on prose alone, or on ASCII/box art, when a diagram would materially help understanding.

## Choosing the diagram type

- `flowchart` — process/decision flow and component/dependency architecture.
- `sequenceDiagram` — cross-service, request/response, and interaction flows (calls, events, outbox/integration paths).
- Other types (class, state, timeline) only when they genuinely fit the subject.

## Rules

- Keep each diagram faithful to the actual code, docs, and contracts. Never invent services, events, or flows that do not exist.
- Small and readable with one idea per diagram — split rather than cram.
- Label edges/arrows where the relationship matters.
- In persisted Markdown docs, apply the same rule inside the doc, not only in chat.

## When to skip

Skip the diagram when it would add no understanding: a one-line status update, a trivial yes/no, a copy-paste-ready commit message or command, or a short code snippet where the code itself is the explanation. Do not force a diagram into every reply.
