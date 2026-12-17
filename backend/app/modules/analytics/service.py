from datetime import date, datetime, time, timezone
from decimal import Decimal, ROUND_HALF_UP
from zoneinfo import ZoneInfo
from app.core.errors import DomainError, forbidden
from .schemas import SalesRead


def require_permission(user, permission: str):
    if permission not in user.permissions:
        raise forbidden()


def require_store(user, store_id: int):
    if store_id not in user.allowed_stores:
        raise forbidden()


def period_bounds(start: date, end: date):
    if not 1 <= (end - start).days <= 366:
        raise DomainError("INVALID_PERIOD", "Require 1–366 days; end is exclusive", 422)
    tz = ZoneInfo("Asia/Taipei")
    try:
        return tuple(datetime.combine(d, time.min, tzinfo=tz).astimezone(timezone.utc) for d in (start, end))
    except (OverflowError, ValueError):
        raise DomainError("INVALID_PERIOD", "Date out of supported range", 422) from None


def money(value):
    return Decimal(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


class AnalyticsService:
    def __init__(self, repository):
        self.repository = repository

    def stores(self, user):
        require_permission(user, "stores:read")
        return self.repository.stores(user.allowed_stores)

    def products(self, user, limit, offset):
        require_permission(user, "products:read")
        return self.repository.products(user.allowed_stores, limit, offset)

    def orders(self, user, store_id, limit, offset, status):
        require_permission(user, "orders:read")
        require_store(user, store_id)
        return self.repository.orders(store_id, user.allowed_stores, limit, offset, status)

    def sales(self, user, store_id, start, end):
        require_permission(user, "sales:read")
        require_store(user, store_id)
        start_utc, end_utc = period_bounds(start, end)
        row = self.repository.sales(store_id, user.allowed_stores, start_utc, end_utc)
        gross, discount, refunds = (money(row[k]) for k in ("gross_sales", "discount", "refunds"))
        before = gross - discount
        count = row["order_count"]
        return SalesRead(store_id=store_id, start=start, end=end, gross_sales=gross,
                         discount=discount, sales_before_refunds=before, refunds=refunds,
                         net_sales=before-refunds, order_count=count,
                         average_order_value=money(before / count) if count else None)
