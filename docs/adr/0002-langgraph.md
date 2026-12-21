# ADR-0002: Use LangGraph for controlled orchestration

- Date: 2026-12-15
- Status: Accepted for v0.3 foundation scope
- Scope: BizOps AI MVP

## Context

Multi-step analysis uses tool selection, state, evidence validation and bounded retries.

## Alternatives considered

Single LLM request; hand-written state machine; LangGraph.

## Decision

Use explicit graph nodes/edges and typed state; enforce terminal conditions and budgets in code.

## Consequences / trade-offs

Explicit state and recovery semantics; framework dependency, learning and persistence overhead.

## Revisit criteria

Simple workflow no longer needs graph, or framework constraint blocks verified requirements.

## Verification

Implemented foundation subset; see [Agent Design](../AGENT_DESIGN.md) and [Test Report](../TEST_REPORT.md). Production gates remain.
