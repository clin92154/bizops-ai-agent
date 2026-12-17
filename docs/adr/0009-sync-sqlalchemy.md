# ADR 0009 — Synchronous SQLAlchemy for backend foundation

Status: Implemented in source; live verification pending. Date: 2026-12-17.

Context: first deliverable needs relational integrity, explicit transaction scopes, testable permissions and minimal complexity. Alternatives: Django ORM/Django REST Framework, async SQLAlchemy, direct driver.

Decision: FastAPI sync `def` routes with SQLAlchemy 2.0 ORM for identity, fixed Core/text queries for analytics, two independent Engine pools, short-lived Sessions or connection transactions. Alembic explicit migration snapshots.

Consequences: simple lifecycle and Django bridge; blocking I/O uses threadpool, throughput limited by worker/pool capacity. Revisit after measured concurrency/latency, or when Agent uses parallel I/O; never share AsyncSession among tasks.
