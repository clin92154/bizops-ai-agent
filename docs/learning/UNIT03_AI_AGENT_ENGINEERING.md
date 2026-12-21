# Unit 03 — AI Agent Engineering

A: LLM vs Agent, tokens/context window, rate/cost estimate, bounded retry.
B: prompt/context engineering, structured output vs JSON mode, validation vs authorization, grounding and abstention.
C: tool registry, trusted execution, MCP distinction, idempotency and deadline; raw SQL prohibited.
D: LangGraph node/state/conditional edge, replay, checkpoint and fencing.
E: thread vs run vs request, explicit preference store vs checkpoint, freshness, access isolation.
F: golden dataset, task success vs API success, deterministic eval, metrics/traces, P95, SLO/error budget, security quality gate.

See [Agent architecture](../AGENT_DESIGN.md), [Security](../AGENT_SECURITY.md), [Evaluation](../EVALUATION_PLAN.md), [Test report](../TEST_REPORT.md).

Suggested interview drills: explain why 202 is not task success; how crash after tool read but before checkpoint is replayed; why model schema cannot authorize; why external 429 must not cause liveness restart; why use one runtime DB role with application owner ACL today and what production separation needs. Theory A–F complete; next RAG/MCP after v0.3 foundation evidence.
