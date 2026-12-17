# ADR-0003: Use PostgreSQL with pgvector

- Date: 2026-12-15
- Status: Proposed
- Scope: BizOps AI MVP

## Context

Need relational analytics, state and document vectors with minimal infrastructure.

## Alternatives considered

PostgreSQL + pgvector; dedicated Qdrant; managed Pinecone.

## Decision

One PostgreSQL instance with separate schemas/roles and appropriate indexes; measure retrieval quality.

## Consequences / trade-offs

Simpler operations; workload contention and shared failure domain, specialized search may need another service.

## Revisit criteria

Load test shows vector or SQL workloads miss agreed goals after tuning; assess alternatives by benchmark.

## Verification

Pending implementation, tests and design review; see [system design](../SYSTEM_DESIGN.md) and [PRD](../PRD.md).
