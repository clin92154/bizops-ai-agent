# ADR 0011 — Explicit operational metric semantics

Status: Implemented in source; live verification pending. Date: 2026-12-17.

Context: sales, discounts and refunds are different grains and timestamps. Joining child tables directly duplicates money.

Decision: decimal money, Asia/Taipei calendar windows converted to UTC, separate sales/refund aggregate CTEs, completed orders only, refund event date, null AOV for zero orders, half-up rounding. Compare against golden synthetic data.

Consequences: reproducible metrics; not accounting recognition or item-level refund allocation. Revisit upon settlement and item-level refund requirements.
