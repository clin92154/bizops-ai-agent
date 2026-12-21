# ADR-0012: Durable runs, application-managed checkpoints and fenced worker

- Date: 2026-12-21
- Status: Accepted for foundation scope, not production
- Alternatives: synchronous request, background in-memory task, Redis queue, LangGraph PostgresSaver.
- Decision: use PostgreSQL transactional queue on existing runtime schema and explicit LangGraph checkpoints per stage, leased claim token, idempotency key / request hash, immutable evidence and explicit preference. No separate service dependency. 202 only after insert commit.
- Consequence: replay may repeat read-only external calls, cannot guarantee exactly once; shared runtime role is trusted and owner ACL application-enforced. No tenant model; no automatic conversation-history injection. Queue polling/retention/load limits and cross-process telemetry need hardening.
- Verification: see AGENT_DESIGN, EVALUATION_PLAN and TEST_REPORT.
