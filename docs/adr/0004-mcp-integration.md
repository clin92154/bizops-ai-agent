# ADR-0004: Use a separate MCP server for business tools

- Date: 2026-12-15
- Status: Proposed
- Scope: BizOps AI MVP

## Context

Need portable tool schemas and integration with mock ERP/POS.

## Alternatives considered

Direct REST adapters; custom tool protocol; MCP.

## Decision

One MCP server with read-only tools; MCP client in backend; REST adapter inside server. Validate credentials and scope on both sides.

## Consequences / trade-offs

Standardized tool interface and learning value; extra dependency and network/auth failure modes.

## Revisit criteria

Tool integration becomes trivial or protocol/transport constraints outweigh value; compare direct adapter.

## Verification

Pending implementation, tests and design review; see [system design](../SYSTEM_DESIGN.md) and [PRD](../PRD.md).
