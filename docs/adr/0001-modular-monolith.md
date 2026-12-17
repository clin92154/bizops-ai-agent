# ADR-0001: Adopt modular monolith for the backend

- Date: 2026-12-15
- Status: Proposed
- Scope: BizOps AI MVP

## Context

One developer, bounded MVP, multiple business modules.

## Alternatives considered

Unstructured monolith; microservices; modular monolith.

## Decision

FastAPI modular monolith with explicit module interfaces; separate MCP tool service.

## Consequences / trade-offs

Fewer network dependencies and simpler tests/deployments; backend modules share release cycle and resources.

## Revisit criteria

Measured resource contention or independently owned deployment requirements; profile before extracting a worker.

## Verification

Pending implementation, tests and design review; see [system design](../SYSTEM_DESIGN.md) and [PRD](../PRD.md).
