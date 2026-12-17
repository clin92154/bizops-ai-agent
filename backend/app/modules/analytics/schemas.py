from datetime import date, datetime
from decimal import Decimal
from pydantic import BaseModel


class StoreRead(BaseModel):
    store_id: int
    store_name: str
    region: str


class ProductRead(BaseModel):
    product_id: int
    product_name: str
    category: str
    current_price: Decimal


class OrderRead(BaseModel):
    order_id: int
    store_id: int
    ordered_at: datetime
    status: str


class SalesRead(BaseModel):
    store_id: int
    start: date
    end: date
    timezone: str = "Asia/Taipei"
    currency: str = "TWD"
    gross_sales: Decimal
    discount: Decimal
    sales_before_refunds: Decimal
    refunds: Decimal
    net_sales: Decimal
    order_count: int
    average_order_value: Decimal | None
