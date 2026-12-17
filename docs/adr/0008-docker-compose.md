# ADR-0008: Use Docker Compose for MVP deployment

- Date: 2026-12-15
- Status: Proposed
- Scope: BizOps AI MVP

## Context

Local reproducibility and a low-cost optional single-VM demo are initial goals.

## Alternatives considered

Manual deployment; Docker Compose; Kubernetes.

## Decision

Use Compose, Nginx, private service network, persistent volume and CI. Keep cloud choice open.

## Consequences / trade-offs

Simple deployment and reproducibility; single-VM failure domain and limited orchestration.

## Revisit criteria

Measured need for multi-node scheduling, independent scaling or HA; design DB and dependency redundancy separately.

## Verification

Pending implementation, tests and design review; see [system design](../SYSTEM_DESIGN.md) and [PRD](../PRD.md).
