# ADR-0005: Use a common LLM adapter

- Date: 2026-12-15
- Status: Accepted for v0.3 foundation scope
- Scope: BizOps AI MVP

## Context

Provider-specific APIs and capabilities vary.

## Alternatives considered

Direct SDK calls from each module; common adapter; multiple providers immediately.

## Decision

Use common typed interface and one initial provider; LangChain where useful. Keep provider-specific capabilities explicit.

## Consequences / trade-offs

Less coupling and easier stubbing; abstraction maintenance, non-identical tool/output support.

## Revisit criteria

Required features cannot fit abstraction; run compatibility and evaluation tests before switching providers.

## Verification

Implemented foundation subset; see [Agent Design](../AGENT_DESIGN.md) and [Test Report](../TEST_REPORT.md). Production gates remain.
