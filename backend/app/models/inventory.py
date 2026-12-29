from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, Row
from .catalog import ProductVariant


class Warehouse(Row, Base):
    __tablename__ = "warehouses"
    code: Mapped[str] = mapped_column(String(20), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    address: Mapped[str] = mapped_column(Text, default="")
    pincode: Mapped[str] = mapped_column(String(6), default="")
    state_code: Mapped[str] = mapped_column(String(2), default="33")
    pickup_location: Mapped[str] = mapped_column(String(60), default="")  # name registered with the shipping provider
    priority: Mapped[int] = mapped_column(default=0)
    is_active: Mapped[bool] = mapped_column(default=True)


class InventoryLevel(Row, Base):
    __tablename__ = "inventory_levels"
    variant_id: Mapped[int] = mapped_column(ForeignKey("product_variants.id", ondelete="CASCADE"))
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id", ondelete="RESTRICT"), index=True)
    on_hand: Mapped[int] = mapped_column(default=0)
    reserved: Mapped[int] = mapped_column(default=0)
    damaged: Mapped[int] = mapped_column(default=0)
    returned: Mapped[int] = mapped_column(default=0)
    variant: Mapped[ProductVariant] = relationship()
    warehouse: Mapped[Warehouse] = relationship(lazy="joined")
    # The database itself refuses an oversell, whatever the application does.
    __table_args__ = (UniqueConstraint("variant_id", "warehouse_id"), CheckConstraint(
        "on_hand >= 0 AND reserved >= 0 AND reserved <= on_hand AND damaged >= 0 AND returned >= 0", name="no_oversell"))


class InventoryTransaction(Row, Base):
    __tablename__ = "inventory_transactions"
    variant_id: Mapped[int] = mapped_column(ForeignKey("product_variants.id", ondelete="CASCADE"), index=True)
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id", ondelete="RESTRICT"))
    kind: Mapped[str] = mapped_column(String(24), index=True)
    bucket: Mapped[str] = mapped_column(String(12), default="on_hand")
    qty: Mapped[int]
    reference: Mapped[str] = mapped_column(String(80), default="", index=True)
    note: Mapped[str] = mapped_column(String(300), default="")
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    variant: Mapped[ProductVariant] = relationship()
    warehouse: Mapped[Warehouse] = relationship(lazy="joined")


class StockReservation(Row, Base):
    __tablename__ = "stock_reservations"
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), index=True)
    variant_id: Mapped[int] = mapped_column(ForeignKey("product_variants.id", ondelete="CASCADE"))
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id", ondelete="RESTRICT"))
    qty: Mapped[int]
    status: Mapped[str] = mapped_column(String(10), default="held")  # held | consumed | released | restocked
    expires_at: Mapped[datetime]
    __table_args__ = (Index("ix_reservations_expiry", "status", "expires_at"),)


class Supplier(Row, Base):
    __tablename__ = "suppliers"
    name: Mapped[str] = mapped_column(String(160))
    contact_name: Mapped[str] = mapped_column(String(120), default="")
    email: Mapped[str] = mapped_column(String(254), default="")
    phone: Mapped[str] = mapped_column(String(20), default="")
    gstin: Mapped[str] = mapped_column(String(15), default="")
    address: Mapped[str] = mapped_column(Text, default="")
    lead_time_days: Mapped[int] = mapped_column(default=7)
    is_active: Mapped[bool] = mapped_column(default=True)


class PurchaseOrder(Row, Base):
    __tablename__ = "purchase_orders"
    number: Mapped[str] = mapped_column(String(30), unique=True)
    supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.id", ondelete="RESTRICT"), index=True)
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id", ondelete="RESTRICT"))
    status: Mapped[str] = mapped_column(String(12), default="draft")  # draft | sent | partial | received | cancelled
    expected_on: Mapped[date | None]
    notes: Mapped[str] = mapped_column(Text, default="")
    supplier: Mapped[Supplier] = relationship(lazy="joined")
    warehouse: Mapped[Warehouse] = relationship(lazy="joined")
    items: Mapped[list["PurchaseOrderItem"]] = relationship(cascade="all, delete-orphan", lazy="selectin")


class PurchaseOrderItem(Row, Base):
    __tablename__ = "purchase_order_items"
    purchase_order_id: Mapped[int] = mapped_column(ForeignKey("purchase_orders.id", ondelete="CASCADE"), index=True)
    variant_id: Mapped[int] = mapped_column(ForeignKey("product_variants.id", ondelete="RESTRICT"))
    qty: Mapped[int]
    received_qty: Mapped[int] = mapped_column(default=0)
    unit_cost: Mapped[Decimal]
    variant: Mapped[ProductVariant] = relationship(lazy="joined")
    __table_args__ = (CheckConstraint("qty > 0 AND received_qty >= 0 AND received_qty <= qty", name="qty"),)
