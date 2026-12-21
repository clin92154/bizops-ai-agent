# ADR-0013: Strict plan, backend-owned parameters, deterministic result

- Date: 2026-12-21
- Status: Accepted
- Alternatives: unrestricted tool calling, model-generated SQL, free-form final narrative.
- Decision: one registered read-only tool, explicit store/date scope API, typed enum plan only; classify via fake or opt-in Responses parse; never pass provider-supplied IDs to DB. Reauthorize at worker and result access.
- Trade-off: conservative scope and no fluent model narrative, fewer intents. In return deterministic amounts and evidence, small attack surface. Expand with explicitly authorized tools, not raw SQL.
- Verification: schema, fake eval, real PG arithmetic and role-denial tests.
