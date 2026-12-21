"""A one-tool allowlist; arguments originate only from validated RunCreate."""
from datetime import datetime, timezone
from uuid import uuid5, NAMESPACE_URL

from app.modules.analytics.service import require_permission, require_store
from app.core.errors import forbidden

from .schemas import Evidence, RunCreate


def authorize(principal, request: RunCreate):
    if principal is None:
        raise forbidden()
    require_permission(principal, "sales:read")
    require_store(principal, request.store_id)


class ToolRegistry:
    def __init__(self, analytics, identity):
        self.analytics = analytics
        self.identity = identity

    def principal(self, user_id, request):
        principal = self.identity.principal(user_id)
        authorize(principal, request)
        return principal

    def run(self, name, *, owner_id, run_id, request, period):
        if name != "get_sales" or period not in {"current", "previous"}:
            raise ValueError("Tool not allowed")
        principal = self.principal(owner_id, request)
        start, end = (request.start, request.end) if period == "current" else (request.compare_start, request.compare_end)
        if start is None or end is None:
            raise ValueError("Period missing")
        result = self.analytics.sales(principal, request.store_id, start, end)
        self.principal(owner_id, request)  # recheck when DB result returns
        return Evidence(
            evidence_id=uuid5(NAMESPACE_URL, f"bizops:{run_id}:{period}"),
            period=period, store_id=request.store_id, start=start, end=end,
            gross_sales=str(result.gross_sales), discount=str(result.discount),
            refunds=str(result.refunds), net_sales=str(result.net_sales),
            order_count=result.order_count,
            average_order_value=str(result.average_order_value) if result.average_order_value is not None else None,
            as_of=datetime.now(timezone.utc),
        )
