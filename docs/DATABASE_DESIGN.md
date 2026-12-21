# Database Design — Milestone 02

Version: 0.2.0 | Implemented in migration `0001_foundation`; live PostgreSQL verification pending.

## 1. Scope and schema ownership

PostgreSQL 16 is the local baseline. `business` contains synthetic retail records; `identity` contains accounts and grants. `knowledge` and `runtime` are reserved empty schemas until Units 03–04. No pgvector extension, documents, conversations, or checkpoints are implemented yet. An order is the transaction header; an order item is a line; a refund is an order-level event. Inventory will be sourced from mock ERP/MCP later. No real business data.

## 2. Business ERD

[Static SVG preview](database/business_erd.svg) · [Graphviz source](database/business_erd.dot) · [Mermaid source](database/business_erd.mmd)

```mermaid
erDiagram
    STORES ||--o{ ORDERS : receives
    ORDERS ||--o{ ORDER_ITEMS : contains
    PRODUCTS ||--o{ ORDER_ITEMS : sold_as
    ORDERS ||--o{ REFUNDS : has
    STORES {
        bigint store_id PK
        varchar store_name
        varchar region
    }
    PRODUCTS {
        bigint product_id PK
        varchar product_name
        varchar category
        numeric current_price
    }
    ORDERS {
        bigint order_id PK
        bigint store_id FK
        timestamptz ordered_at
        varchar status
    }
    ORDER_ITEMS {
        bigint order_item_id PK
        bigint order_id FK
        bigint product_id FK
        integer quantity
        numeric unit_price
        numeric discount_amount
    }
    REFUNDS {
        bigint refund_id PK
        bigint order_id FK
        numeric refund_amount
        timestamptz refunded_at
    }
```

The ERD reflects **physical constraints**: an order may contain zero lines in the database. Completed orders should contain at least one line, but the cross-row rule is deferred to future controlled ingestion. `order_items` resolves the many-to-many relationship between orders and products. Transaction price is distinct from the current catalog price, not redundant normalization data.

## 3. Identity ERD

[Static SVG preview](database/identity_erd.svg) · [Graphviz source](database/identity_erd.dot) · [Mermaid source](database/identity_erd.mmd)

```mermaid
erDiagram
    USERS ||--o{ USER_ROLES : assigned
    ROLES ||--o{ USER_ROLES : identifies
    ROLES ||--o{ ROLE_PERMISSIONS : grants
    PERMISSIONS ||--o{ ROLE_PERMISSIONS : identifies
    USERS ||--o{ USER_STORE_ACCESS : authorized
    STORES ||--o{ USER_STORE_ACCESS : scoped
    USERS {
        bigint user_id PK
        varchar email UK
        text password_hash
        boolean is_active
    }
    ROLES {
        bigint role_id PK
        varchar role_name UK
    }
    PERMISSIONS {
        bigint permission_id PK
        varchar permission_name UK
    }
    USER_ROLES {
        bigint user_id PK,FK
        bigint role_id PK,FK
    }
    ROLE_PERMISSIONS {
        bigint role_id PK,FK
        bigint permission_id PK,FK
    }
    USER_STORE_ACCESS {
        bigint user_id PK,FK
        bigint store_id PK,FK
    }
    STORES {
        bigint store_id PK
    }
```

All identity junction tables have composite primary keys. `identity.user_store_access.store_id` references `business.stores.store_id`. The application reads effective permissions by joining roles and permissions. Admin is not automatically a business analyst.

## 4. Data dictionary

| Table | Grain / primary key | Fields and constraints |
|---|---|---|
| business.stores | one store / store_id | BIGINT identity; store_name VARCHAR(100), region VARCHAR(50), non-null |
| business.products | one product / product_id | name VARCHAR(200), category VARCHAR(100), current_price NUMERIC(12,2) >= 0 |
| business.orders | one order / order_id | store FK, ordered_at TIMESTAMPTZ, status pending/completed/cancelled |
| business.order_items | one line / order_item_id | order FK, product FK, quantity INTEGER > 0, historical unit_price NUMERIC(12,2) >= 0, discount_amount >= 0 and <= quantity × unit_price |
| business.refunds | one refund event / refund_id | order FK, refund_amount NUMERIC(12,2) > 0, refunded_at TIMESTAMPTZ |
| identity.users | one account / user_id | email VARCHAR(254) unique, Argon2id password_hash TEXT, active boolean |
| identity.roles | one role / role_id | role_name unique |
| identity.permissions | one permission / permission_id | permission_name unique |
| identity.user_roles | one assignment / user_id + role_id | FKs to users and roles |
| identity.role_permissions | one grant / role_id + permission_id | FKs to roles and permissions |
| identity.user_store_access | one store grant / user_id + store_id | FKs to users and stores |

All generated numeric IDs use `GENERATED ALWAYS AS IDENTITY`; foreign key deletion defaults to NO ACTION. Email is normalized to lowercase at seed/login; a future account writer must enforce normalization and uniqueness. Money uses exact numeric types; API returns strings. No monetary float calculations.

## 5. Semantic layer / business metrics

Business timezone: Asia/Taipei, currency TWD. `start` inclusive, `end` exclusive; calendar dates converted to UTC instants. Window 1–366 days. Sales are attributed by `ordered_at` for currently completed orders; refunds by `refunded_at` for completed orders, even when the sale happened earlier. This is a simplified operational definition, not financial accounting recognition.

| Metric | Rule |
|---|---|
| Gross sales | SUM(quantity × unit_price) of completed orders in window |
| Discount | SUM(line-level discount_amount) |
| Sales before refunds | gross − discount |
| Refunds | SUM(refund_amount) for refund events in window |
| Net sales | sales before refunds − refunds (may be negative) |
| Order count | COUNT(order headers), not item count |
| AOV | sales before refunds / order count; null if zero; round half-up to 2 decimals |
| MoM growth (future) | (current − prior) / prior; null if prior zero; compare equivalent calendar windows |

The implemented query uses two independent aggregate CTEs and combines only scalar totals. This avoids JOIN fan-out. It does **not** attribute refunds to products; item-level refund allocation and historical status/settlement events are deferred.

### Synthetic golden fixture

Taipei Nov 2026 has two completed orders (four lines): gross 600, discount 10, before refunds 590, refunds 150 (including 25 from an October sale), net 440, AOV 295. An order at exactly Dec 1 00:00 Taipei time and a pending order are excluded. December refund 20 is excluded. Taoyuan net 900. The seed script refuses nonempty DBs and does not hard-code generated IDs. Regression tests use these facts rather than LLM-generated answers.

## 6. Indexes and transactions

| Index | Workload |
|---|---|
| orders(store_id, ordered_at) | store/date filtering, ordering |
| order_items(order_id) | scoped order joins |
| order_items(product_id) | product analytics / FK lookups |
| refunds(order_id) | join to order |
| refunds(refunded_at) | refund date range |

PK/unique indexes are automatic; FK columns are not automatically indexed in PostgreSQL. Index benefit depends on data distribution; no performance benchmark claimed. Measure using `EXPLAIN (ANALYZE, BUFFERS)` on disposable synthetic data and compare actual rows, loops, buffers, timings. `EXPLAIN ANALYZE` executes the query. Monitor `pg_stat_activity`, locks, pool saturation; `pg_stat_statements` requires separate extension setup. Use short transactions; never hold a DB connection while waiting for an LLM.

## 7. Migration and outstanding integrity rules

The [offline DDL snapshot](database/0001_foundation.sql) is generated by Alembic, not executed on PostgreSQL here. Standalone diagrams: [business](database/business_erd.mmd), [identity](database/identity_erd.mmd). Migration role provisions tables; runtime roles are distinct. Upgrade from empty DB, test downgrade only on disposable DB, and review future autogenerate output (policies, custom SQL, schemas and extension not fully inferred).

Remaining: completed-order line invariant, cumulative refunds <= refundable amount (including concurrent writers), product-level refund allocation, consistent order status history, ingestion idempotency, cross-store inventory snapshots. Because milestone 02 only exposes read operations, no public business write API can violate those rules, but future ingestion must enforce them.

References: [PostgreSQL constraints](https://www.postgresql.org/docs/16/ddl-constraints.html), [indexes](https://www.postgresql.org/docs/16/indexes.html), [RLS](https://www.postgresql.org/docs/16/ddl-rowsecurity.html), [transaction isolation](https://www.postgresql.org/docs/16/transaction-iso.html), [Alembic autogenerate](https://alembic.sqlalchemy.org/en/latest/autogenerate.html).

## v0.3 runtime schema

See [0002 migration SQL](database/0002_agent_runtime.sql), [runtime ERD](database/runtime_erd.mmd) and [Agent Design](AGENT_DESIGN.md). Upgrade existing populated v0.2 data without dropping tables. Conversations owner FK; runs composite FK to owner/thread and unique(owner, idempotency_key); one checkpoint per run with stage/version, unique tool operation per logical period, unique evidence per run/period, explicit user preference. Business/identity tables unchanged. Runtime uses explicit DDL/fixed SQL, intentionally excluded from ORM autogenerate. Downgrade drops runtime data only: destructive, isolated test or approved backup/restore only. Provision separate role before upgrade; does not rotate credentials.
