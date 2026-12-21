# ADR-0006: Persist agent state in PostgreSQL

- Date: 2026-12-15
- Status: Accepted for v0.3 foundation scope
- Scope: BizOps AI MVP

## Context

In-memory sessions disappear on restart and differ across replicas.

## Alternatives considered

Python memory; PostgreSQL; Redis.

## Decision

Use durable checkpoints and conversation/run repositories; enforce thread ownership, transaction/version rules and idempotency.

## Consequences / trade-offs

Recovery and shared state; write load, retention and concurrency complexity.

## Revisit criteria

Measured persistence bottleneck or different recovery/retention needs; assess cache or dedicated store.

## Verification

Implemented foundation subset; see [Agent Design](../AGENT_DESIGN.md) and [Test Report](../TEST_REPORT.md). Production gates remain.
