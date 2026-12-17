from datetime import date
from typing import Literal
from fastapi import APIRouter, Depends, Path, Query
from app.modules.identity.dependencies import get_current_user
from app.modules.identity.schemas import Principal
from .dependencies import get_analytics_service
from .schemas import StoreRead, ProductRead, OrderRead, SalesRead

from app.core.errors import ErrorEnvelope

router = APIRouter(tags=["analytics"], responses={401: {"model": ErrorEnvelope}, 403: {"model": ErrorEnvelope}})


@router.get("/stores", response_model=list[StoreRead])
def stores(user: Principal = Depends(get_current_user), service=Depends(get_analytics_service)):
    return service.stores(user)


@router.get("/products", response_model=list[ProductRead])
def products(limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0, le=10000),
             user: Principal = Depends(get_current_user), service=Depends(get_analytics_service)):
    return service.products(user, limit, offset)


@router.get("/stores/{store_id}/orders", response_model=list[OrderRead])
def orders(store_id: int = Path(gt=0, le=9223372036854775807),
           limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0, le=10000),
           status: Literal["pending", "completed", "cancelled"] | None = None,
           user: Principal = Depends(get_current_user), service=Depends(get_analytics_service)):
    return service.orders(user, store_id, limit, offset, status)


@router.get("/analytics/sales", response_model=SalesRead)
def sales(store_id: int = Query(gt=0, le=9223372036854775807),
          start: date = Query(), end: date = Query(),
          user: Principal = Depends(get_current_user), service=Depends(get_analytics_service)):
    return service.sales(user, store_id, start, end)
