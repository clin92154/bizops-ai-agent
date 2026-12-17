from datetime import datetime
from decimal import Decimal
from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, Identity, Index, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column
from app.core.database import Base


class Store(Base):
    __tablename__ = "stores"
    __table_args__ = {"schema": "business"}
    store_id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    store_name: Mapped[str] = mapped_column(String(100))
    region: Mapped[str] = mapped_column(String(50))


class Product(Base):
    __tablename__ = "products"
    __table_args__ = (CheckConstraint("current_price >= 0", name="ck_product_price"), {"schema": "business"})
    product_id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    product_name: Mapped[str] = mapped_column(String(200))
    category: Mapped[str] = mapped_column(String(100))
    current_price: Mapped[Decimal] = mapped_column(Numeric(12, 2))


class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (CheckConstraint("status IN ('pending','completed','cancelled')", name="ck_order_status"),
                      Index("idx_orders_store_date", "store_id", "ordered_at"), {"schema": "business"})
    order_id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    store_id: Mapped[int] = mapped_column(ForeignKey("business.stores.store_id"))
    ordered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(20))


class OrderItem(Base):
    __tablename__ = "order_items"
    __table_args__ = (CheckConstraint("quantity > 0", name="ck_item_quantity"),
                      CheckConstraint("unit_price >= 0", name="ck_item_price"),
                      CheckConstraint("discount_amount >= 0 AND discount_amount <= quantity * unit_price", name="ck_item_discount"),
                      Index("idx_items_order", "order_id"), Index("idx_items_product", "product_id"), {"schema": "business"})
    order_item_id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("business.orders.order_id"))
    product_id: Mapped[int] = mapped_column(ForeignKey("business.products.product_id"))
    quantity: Mapped[int] = mapped_column(Integer)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    discount_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), server_default="0")


class Refund(Base):
    __tablename__ = "refunds"
    __table_args__ = (CheckConstraint("refund_amount > 0", name="ck_refund_amount"),
                      Index("idx_refunds_order", "order_id"), Index("idx_refunds_date", "refunded_at"), {"schema": "business"})
    refund_id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("business.orders.order_id"))
    refund_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    refunded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
