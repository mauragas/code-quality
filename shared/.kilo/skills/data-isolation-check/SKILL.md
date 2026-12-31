---
name: data-isolation-check
description: >-
  Verify tenant/user data isolation for queries, endpoints,
  webhooks, workers, and sync paths: owner context source,
  explicit scoping through the call chain, read/write
  isolation, and cross-owner negative tests. Use when adding
  or reviewing owner-scoped code or debugging cross-tenant /
  cross-user data leaks.
---

# Data isolation check — tenant or per-user scope

Applies wherever data is partitioned by tenant or by user (multitenant services, per-user sync, library/profile stores). The invariant is identical either way: one owner's data must never be readable, writable, or inferable by another, including on error paths.

## When to use

- Adding/reviewing handlers, projections, endpoints, or workers that touch owner-scoped data.
- Webhook/internal callback endpoints that may bypass the normal auth/tenant middleware.
- Auditing sync/import paths that accept externally supplied owner identifiers.
- Adding tests for cross-owner visibility or not-found behavior.

## Checklist

### 1. Confirm the owner source

- Protected endpoints take the owner from the authenticated context (tenant accessor / validated auth claims), never from a client-supplied id alone.
- Endpoints that bypass auth middleware (webhooks, internal callbacks) may do so only if they resolve the owner from a trusted correlation source (provisioned identifier, validated route value/callback data) and validate it against local correlation data.
- Never trust an externally supplied owner identifier without validation. Malformed/absent ids fail closed.

### 2. Follow the owner through the call chain

- Pass the owner id explicitly into commands, queries, ports, and workers.
- Do not read owner context from static/ambient state mid-flow; if an ambient accessor is set, set it before dispatching downstream work, and scope it per unit of work (per request/message), never process-wide.

### 3. Verify read isolation

- Use owner-scoped sessions/queries where the store supports them; where documents/views are shared, add explicit owner filters to every query.
- Detail reads return `null`/`NotFound` when the resource exists for another owner — existence must not leak through different status codes or error text.

### 4. Verify write isolation

- Commands, events, and persisted documents carry the correct owner id; projections/read models persist it when later reads depend on it.
- Conditional writes (ETag/revision checks) must be scoped per owner; surface conflicts as outcomes instead of forcing unconditional overwrites.

### 5. Review background and integration paths

- Workers/consumers derive owner context per message before tenant-sensitive work.
- Infrastructure documents (outbox, idempotency) may be unscoped, but business reads still need explicit owner filtering.
- If a webhook cannot safely resolve ownership, return a safe failure or provider no-op rather than guessing.

### 6. Test the negative path

- Fresh owner id per scenario.
- Cross-owner assertion: seed as owner A, query/act as owner B, expect `NotFound`/`null`/`409`/safe no-op as appropriate.
- Prefer a dedicated isolation test class when the repo has an integration/HTTP-slice harness.

## Red flags

- Ambient owner context set after a handler call, or leaked across requests/messages.
- Shared view/document queried without an owner filter.
- Detail handler loads by id and returns without verifying ownership.
- Webhook trusts externally supplied owner id without local correlation.
- Tests cover happy paths only and never prove separation.

## Output

Summarize: where owner context enters the flow; how reads and writes are scoped; any unscoped exceptions and their explicit filters; cross-owner risks found; tests present or still needed.
