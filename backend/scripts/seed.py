"""Seed a fresh local/test DB. Refuse production and nonempty DBs; do not overwrite."""
import os
from datetime import datetime, timezone
from decimal import Decimal
from sqlalchemy import URL, create_engine, insert, select, func
from app.modules.analytics.models import Store, Product, Order, OrderItem, Refund
from app.modules.identity.models import User, Role, Permission, RolePermission, UserRole, UserStoreAccess
from app.security.password import hash_password


def dt(day):
    return datetime.fromisoformat(day).astimezone(timezone.utc)


def main():
    name = os.environ.get("DB_NAME", "bizops_dev")
    if os.environ.get("APP_ENV") not in {"development", "test"} or name not in {"bizops_dev", "bizops_test"}:
        raise SystemExit("Seed is restricted to bizops_dev / bizops_test")
    password = os.environ["DEMO_PASSWORD"]
    if len(password) < 12:
        raise SystemExit("DEMO_PASSWORD must contain at least 12 characters")
    engine = create_engine(URL.create("postgresql+psycopg", username="bizops_migrator",
                          password=os.environ["MIGRATION_DB_PASSWORD"], host=os.environ.get("DB_HOST", "db"),
                          port=int(os.environ.get("DB_PORT", "5432")), database=name), hide_parameters=True)
    with engine.begin() as conn:
        if any(conn.scalar(select(func.count()).select_from(model)) for model in (Store, Product, Order, User, Role, Permission)):
            raise SystemExit("Seed requires an empty migrated database; existing data untouched")

        def add(model, pk, **values):
            return conn.execute(insert(model).values(**values).returning(pk)).scalar_one()

        taipei = add(Store, Store.store_id, store_name="台北", region="北部")
        taoyuan = add(Store, Store.store_id, store_name="桃園", region="北部")
        product_a = add(Product, Product.product_id, product_name="咖啡", category="飲料", current_price=Decimal("120.00"))
        product_b = add(Product, Product.product_id, product_name="茶", category="飲料", current_price=Decimal("80.00"))
        # Taipei November: gross 600, discount 10, refunds 150, net 440, 2 completed orders.
        # Two refunds on first order + three lines creates a fan-out regression fixture.
        first = add(Order, Order.order_id, store_id=taipei, ordered_at=dt("2026-11-01T00:00:00+08:00"), status="completed")
        second = add(Order, Order.order_id, store_id=taipei, ordered_at=dt("2026-11-15T12:00:00+08:00"), status="completed")
        other = add(Order, Order.order_id, store_id=taoyuan, ordered_at=dt("2026-11-10T12:00:00+08:00"), status="completed")
        pending = add(Order, Order.order_id, store_id=taipei, ordered_at=dt("2026-11-05T12:00:00+08:00"), status="pending")
        boundary = add(Order, Order.order_id, store_id=taipei, ordered_at=dt("2026-12-01T00:00:00+08:00"), status="completed")
        october = add(Order, Order.order_id, store_id=taipei, ordered_at=dt("2026-10-01T12:00:00+08:00"), status="completed")
        for oid, pid, qty, price, discount in [(first, product_a, 1, 100, 10), (first, product_b, 2, 100, 0),
                    (first, product_a, 1, 100, 0), (second, product_b, 2, 100, 0), (other, product_a, 9, 100, 0),
                    (pending, product_a, 1, 999, 0), (boundary, product_a, 1, 300, 0), (october, product_a, 1, 100, 0)]:
            conn.execute(insert(OrderItem).values(order_id=oid, product_id=pid, quantity=qty,
                                                  unit_price=price, discount_amount=discount))
        for oid, amount, day in [(first, 50, "2026-11-02T12:00:00+08:00"), (first, 75, "2026-11-03T12:00:00+08:00"),
                                 (october, 25, "2026-11-05T12:00:00+08:00"), (second, 20, "2026-12-02T12:00:00+08:00")]:
            conn.execute(insert(Refund).values(order_id=oid, refund_amount=amount, refunded_at=dt(day)))
        roles = {role: add(Role, Role.role_id, role_name=role) for role in ("store_manager", "analyst", "admin")}
        for perm in ("stores:read", "products:read", "orders:read", "sales:read"):
            pid = add(Permission, Permission.permission_id, permission_name=perm)
            for role in ("store_manager", "analyst"):
                conn.execute(insert(RolePermission).values(role_id=roles[role], permission_id=pid))
        for email, role, scope in [("manager@example.test", "store_manager", [taipei]),
                                   ("analyst@example.test", "analyst", [taipei, taoyuan]),
                                   ("admin@example.test", "admin", [])]:
            uid = add(User, User.user_id, email=email, password_hash=hash_password(password), is_active=True)
            conn.execute(insert(UserRole).values(user_id=uid, role_id=roles[role]))
            for sid in scope:
                conn.execute(insert(UserStoreAccess).values(user_id=uid, store_id=sid))
    engine.dispose()
    print("Synthetic demo data inserted. Use the configured demo password; no credentials printed.")


if __name__ == "__main__":
    main()
