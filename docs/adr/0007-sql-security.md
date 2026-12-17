# ADR-0007: Enforce read-only scoped SQL in depth

- Date: 2026-12-15
- Status: Proposed
- Scope: BizOps AI MVP

## Context

Model output and user text are untrusted; cross-store reads and writes are unacceptable.

## Alternatives considered

Prompt-only restrictions; parser-only restrictions; defense in depth.

## Decision

Use read-only non-owner role, approved views/tables/functions, AST validation, parameter binding, transaction-scoped RLS, limits and audit. Separate app-state write role; validate numeric output against evidence.

## Consequences / trade-offs

Reduces impact of individual control failures; additional implementation and adversarial tests; no absolute guarantee.

## Revisit criteria

New business write requirements, security test failure or access-model change; review before enabling any new scope.

## Verification

Pending implementation, tests and design review; see [system design](../SYSTEM_DESIGN.md) and [PRD](../PRD.md).
