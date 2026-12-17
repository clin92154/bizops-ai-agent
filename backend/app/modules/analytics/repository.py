from contextlib import contextmanager
from sqlalchemy import text

# Fixed SQL only; there is deliberately no arbitrary SQL endpoint or LLM SQL executor.
# Sales and refunds have independent date windows; never join the two child tables directly.
SALES_SQL = """
WITH scoped_orders AS (
    SELECT order_id FROM business.orders
    WHERE store_id = :store_id AND status = 'completed'
      AND ordered_at >= :start AND ordered_at < :end
), sales AS (
    SELECT COALESCE(SUM(i.quantity * i.unit_price), 0) AS gross_sales,
           COALESCE(SUM(i.discount_amount), 0) AS discount
    FROM business.order_items i JOIN scoped_orders o USING (order_id)
), refunds AS (
    SELECT COALESCE(SUM(r.refund_amount), 0) AS refunds
    FROM business.refunds r JOIN business.orders o USING (order_id)
    WHERE o.store_id = :store_id AND o.status = 'completed'
      AND r.refunded_at >= :start AND r.refunded_at < :end
)
SELECT sales.gross_sales, sales.discount, refunds.refunds,
       (SELECT COUNT(*) FROM scoped_orders) AS order_count
FROM sales CROSS JOIN refunds
"""


class AnalyticsRepository:
    def __init__(self, engine):
        self.engine = engine

    @contextmanager
    def scoped(self, store_ids: list[int]):
        # Only server-derived integer IDs. GUC is NOT an arbitrary-SQL security boundary.
        if any(type(value) is not int or value <= 0 for value in store_ids):
            raise ValueError("Invalid trusted store scope")
        scope = ",".join(str(v) for v in sorted(set(store_ids)))
        with self.engine.begin() as conn:
            conn.execute(text("SET TRANSACTION READ ONLY"))
            conn.execute(text("SELECT set_config('bizops.store_ids', :scope, true)"), {"scope": scope})
            yield conn
        # Transaction-local scope is reset by PostgreSQL before pool reuse.

    def stores(self, store_ids):
        with self.scoped(store_ids) as conn:
            return [dict(row) for row in conn.execute(text(
                "SELECT store_id, store_name, region FROM business.stores ORDER BY store_id"
            )).mappings()]

    def products(self, store_ids, limit, offset):
        with self.scoped(store_ids) as conn:
            return [dict(row) for row in conn.execute(text(
                "SELECT product_id, product_name, category, current_price FROM business.products "
                "ORDER BY product_id LIMIT :limit OFFSET :offset"
            ), {"limit": limit, "offset": offset}).mappings()]

    def orders(self, store_id, store_ids, limit, offset, status):
        with self.scoped(store_ids) as conn:
            query = "SELECT order_id, store_id, ordered_at, status FROM business.orders WHERE store_id = :store_id"
            params = {"store_id": store_id, "limit": limit, "offset": offset}
            if status is not None:
                query += " AND status = :status"  # static fragment, never client SQL
                params["status"] = status
            query += " ORDER BY ordered_at DESC, order_id DESC LIMIT :limit OFFSET :offset"
            return [dict(row) for row in conn.execute(text(query), params).mappings()]

    def sales(self, store_id, store_ids, start, end):
        with self.scoped(store_ids) as conn:
            return dict(conn.execute(text(SALES_SQL), {"store_id": store_id, "start": start, "end": end}).mappings().one())
