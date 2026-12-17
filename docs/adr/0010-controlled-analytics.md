# ADR 0010 — Controlled analytics before arbitrary Text-to-SQL

Status: Implemented in source; live verification pending. Date: 2026-12-17.

Context: user input and LLM output are untrusted. RLS session GUC can be mutated by a role allowed to run arbitrary SQL.

Decision: fixed parameterized SQL only, backend-derived scope, per-transaction GUC, read-only runtime roles and RLS on all store-owned tables. No general SQL or LLM route in M02. This refines ADR 0007 without asserting arbitrary SQL is already safe.

Consequences: reliable fixed metrics, reduced attack surface, limited query flexibility. Require stronger constrained AST/compiler or DB identity separation and adversarial tests before enabling general Text-to-SQL. Never treat custom GUC as an unforgeable principal.
