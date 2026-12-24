# Architecture Decision Records

All decisions are **Proposed** (v1.0 candidate), dated 2026-12-15. Acceptance requires review; implementation verification is separate. Supersede with a new ADR rather than silently changing historical decisions.

| ID | Decision | Status |
|---|---|---|
| 0001 | [Adopt modular monolith for the backend](0001-modular-monolith.md) | Proposed |
| 0002 | [Use LangGraph for controlled orchestration](0002-langgraph.md) | Proposed |
| 0003 | [Use PostgreSQL with pgvector](0003-pgvector.md) | Proposed |
| 0004 | [Use a separate MCP server for business tools](0004-mcp-integration.md) | Proposed |
| 0005 | [Use a common LLM adapter](0005-llm-adapter.md) | Proposed |
| 0006 | [Persist agent state in PostgreSQL](0006-agent-state.md) | Proposed |
| 0007 | [Enforce read-only scoped SQL in depth](0007-sql-security.md) | Proposed |
| 0008 | [Use Docker Compose for MVP deployment](0008-docker-compose.md) | Proposed |

## Milestone 02 additions

| ID | Decision | Status |
|---|---|---|
| 0009 | [Sync SQLAlchemy](0009-sync-sqlalchemy.md) | Implemented in source; integration pending |
| 0010 | [Controlled analytics](0010-controlled-analytics.md) | Implemented in source; integration pending |
| 0011 | [Decimal metrics](0011-decimal-metrics.md) | Implemented in source; integration pending |

- [ADR-0012 Durable Agent runtime](0012-agent-runtime.md)
- [ADR-0013 Structured plan and deterministic answer](0013-structured-plan.md)
- [ADR-0014 Store-scoped knowledge and MCP](0014-knowledge.md)
