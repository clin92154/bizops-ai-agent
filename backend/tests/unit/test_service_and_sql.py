from datetime import date, datetime, timezone
from decimal import Decimal
import sqlite3
from contextlib import closing
import pytest
from app.modules.analytics.service import AnalyticsService, period_bounds
from app.modules.analytics.repository import SALES_SQL
from app.core.errors import DomainError
from app.security.password import hash_password, verify_password
from app.core.config import Settings


def test_argon2_salt():
    a, b = hash_password("same-password"), hash_password("same-password")
    assert a != b and a.startswith("$argon2id$")
    assert verify_password("same-password", a)
    assert not verify_password("wrong", a)
    assert not verify_password("same-password", "bad-hash")


def test_weak_key_rejected():
    with pytest.raises(ValueError):
        Settings(identity_db_password="x", reader_db_password="y", jwt_secret="short")


def test_period_utc():
    assert period_bounds(date(2026, 11, 1), date(2026, 12, 1)) == (
        datetime(2026, 10, 31, 16, tzinfo=timezone.utc), datetime(2026, 11, 30, 16, tzinfo=timezone.utc))


def test_invalid_period():
    with pytest.raises(DomainError):
        period_bounds(date(2026, 12, 1), date(2026, 11, 1))


def test_zero_orders(manager):
    class Repo:
        def sales(self, *args):
            return {"gross_sales": 0, "discount": 0, "refunds": 25, "order_count": 0}
    result = AnalyticsService(Repo()).sales(manager, 1, date(2026, 11, 1), date(2026, 12, 1))
    assert result.net_sales == Decimal("-25.00") and result.average_order_value is None


def test_fanout_sql_on_portable_fixture():
    # Auxiliary SQL arithmetic regression using SQLite; NOT PostgreSQL/RLS verification.
    with closing(sqlite3.connect(":memory:")) as conn:
        conn.execute("ATTACH DATABASE ':memory:' AS business")
        conn.executescript("""
        CREATE TABLE business.orders(order_id INTEGER, store_id INTEGER, status TEXT, ordered_at TEXT);
        CREATE TABLE business.order_items(order_id INTEGER, quantity INTEGER, unit_price INTEGER, discount_amount INTEGER);
        CREATE TABLE business.refunds(order_id INTEGER, refund_amount INTEGER, refunded_at TEXT);
        INSERT INTO business.orders VALUES (1,1,'completed','2026-11-01'),(2,1,'completed','2026-11-15'),
          (3,2,'completed','2026-11-10'),(4,1,'pending','2026-11-05'),(5,1,'completed','2026-12-01'),(6,1,'completed','2026-10-01');
        INSERT INTO business.order_items VALUES (1,1,100,10),(1,2,100,0),(1,1,100,0),(2,2,100,0),
          (3,9,100,0),(4,1,999,0),(5,1,300,0),(6,1,100,0);
        INSERT INTO business.refunds VALUES (1,50,'2026-11-02'),(1,75,'2026-11-03'),(6,25,'2026-11-05'),(2,20,'2026-12-02');
        """)
        assert conn.execute(SALES_SQL, {"store_id": 1, "start": "2026-11-01", "end": "2026-12-01"}).fetchone() == (600, 10, 150, 2)


def test_postgres_model_metadata_compiles():
    from sqlalchemy.dialects import postgresql
    from sqlalchemy.schema import CreateTable
    from app.core.database import Base
    from app.modules.identity.models import UserStoreAccess
    assert len(Base.metadata.tables) == 11
    sql = str(CreateTable(UserStoreAccess.__table__).compile(dialect=postgresql.dialect()))
    assert "store_id BIGINT NOT NULL" in sql and "REFERENCES business.stores (store_id)" in sql
    for table in Base.metadata.sorted_tables:
        assert str(CreateTable(table).compile(dialect=postgresql.dialect())).strip().startswith("CREATE TABLE")


def test_db_role_urls_are_separate_and_password_encoded():
    settings = Settings(identity_db_password="pass:@/test", reader_db_password="other",
                        jwt_secret="test-key-at-least-thirty-two-characters")
    identity = settings.url("identity")
    reader = settings.url("reader")
    assert identity.username == "bizops_identity" and reader.username == "bizops_reader"
    assert identity.password == "pass:@/test"
    assert identity.password not in str(identity)
    assert "%40" in identity.render_as_string(hide_password=False)
