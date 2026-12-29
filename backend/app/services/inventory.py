"""Stock movements. Every change locks its rows in a fixed order and leaves a transaction record."""
from collections import defaultdict
from datetime import timedelta

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from ..errors import ApiError
from ..models import InventoryLevel, InventoryTransaction, Order, StockReservation, Warehouse, utcnow

BUCKETS = ("on_hand", "damaged", "returned")


def lock_levels(db: Session, variant_ids: list[int]) -> list[InventoryLevel]:
    """Row locks in variant, warehouse order so two checkouts can never deadlock on each other."""
    return list(db.scalars(select(InventoryLevel).join(Warehouse).where(
        InventoryLevel.variant_id.in_(variant_ids), Warehouse.is_active)
        .order_by(InventoryLevel.variant_id, InventoryLevel.warehouse_id)
        .with_for_update(of=InventoryLevel).execution_options(populate_existing=True)))


def level(db: Session, variant_id: int, warehouse_id: int) -> InventoryLevel:
    db.execute(insert(InventoryLevel).values(variant_id=variant_id, warehouse_id=warehouse_id, on_hand=0, reserved=0,
                                             damaged=0, returned=0).on_conflict_do_nothing())
    return db.scalars(select(InventoryLevel).where(InventoryLevel.variant_id == variant_id,
                                                   InventoryLevel.warehouse_id == warehouse_id)
                      .with_for_update(of=InventoryLevel).execution_options(populate_existing=True)).one()


def record(db: Session, variant_id: int, warehouse_id: int, kind: str, qty: int, bucket: str = "on_hand",
           reference: str = "", note: str = "", actor_id: int | None = None) -> None:
    db.add(InventoryTransaction(variant_id=variant_id, warehouse_id=warehouse_id, kind=kind, qty=qty, bucket=bucket,
                                reference=reference, note=note, actor_id=actor_id))


def adjust(db: Session, variant_id: int, warehouse_id: int, delta: int, *, kind: str = "adjustment",
           bucket: str = "on_hand", reference: str = "", note: str = "", actor_id: int | None = None) -> InventoryLevel:
    if bucket not in BUCKETS:
        raise ApiError(422, "bad_bucket", "Choose available, damaged or returned stock.")
    row = level(db, variant_id, warehouse_id)
    new = getattr(row, bucket) + delta
    if new < 0 or (bucket == "on_hand" and new < row.reserved):
        raise ApiError(409, "insufficient_stock",
                       f"That would leave less stock than the {row.reserved} already reserved for orders.")
    setattr(row, bucket, new)
    if delta:
        record(db, variant_id, warehouse_id, kind, delta, bucket, reference, note, actor_id)
    db.flush()
    return row


def reserve(db: Session, order: Order, minutes: int) -> None:
    """Hold stock for an order, or raise naming what ran out. Splits across warehouses by priority."""
    need: dict[int, int] = defaultdict(int)
    names = {}
    for item in order.items:
        need[item.variant_id] += item.qty
        names[item.variant_id] = item.name
    levels: dict[int, list[InventoryLevel]] = defaultdict(list)
    for row in lock_levels(db, sorted(need)):
        levels[row.variant_id].append(row)
    short = [{"variant_id": v, "name": names[v], "available": max(0, sum(r.on_hand - r.reserved for r in levels[v]))}
             for v, q in need.items() if sum(r.on_hand - r.reserved for r in levels[v]) < q]
    if short:
        text = ", ".join(f"{s['name']} ({s['available']} left)" for s in short)
        raise ApiError(409, "out_of_stock", f"Not enough stock for {text}. Update your cart to continue.", short)
    expires = utcnow() + timedelta(minutes=minutes)
    for v, q in sorted(need.items()):
        for row in sorted(levels[v], key=lambda r: (-r.warehouse.priority, r.warehouse_id)):
            take = min(q, row.on_hand - row.reserved)
            if take <= 0:
                continue
            row.reserved += take
            q -= take
            db.add(StockReservation(order_id=order.id, variant_id=v, warehouse_id=row.warehouse_id, qty=take,
                                    expires_at=expires))
            if q == 0:
                break
    db.flush()


def _held(db: Session, order_id: int, status: str) -> list[StockReservation]:
    return list(db.scalars(select(StockReservation).where(StockReservation.order_id == order_id,
                                                          StockReservation.status == status)
                           .order_by(StockReservation.variant_id, StockReservation.warehouse_id)
                           .with_for_update().execution_options(populate_existing=True)))


def consume(db: Session, order: Order) -> bool:
    """Turn a hold into a sale. The held->consumed flip happens under lock, so it can only ever happen once."""
    rows = _held(db, order.id, "held")
    for r in rows:
        lvl = level(db, r.variant_id, r.warehouse_id)
        lvl.on_hand -= r.qty
        lvl.reserved -= r.qty
        r.status = "consumed"
        record(db, r.variant_id, r.warehouse_id, "sale", -r.qty, reference=order.number)
    db.flush()
    return bool(rows)


def release(db: Session, order: Order) -> int:
    rows = _held(db, order.id, "held")
    for r in rows:
        level(db, r.variant_id, r.warehouse_id).reserved -= r.qty
        r.status = "released"
    db.flush()
    return len(rows)


def restock_order(db: Session, order: Order, actor_id: int | None = None) -> int:
    """Put a cancelled, never-shipped order back on the shelf."""
    rows = _held(db, order.id, "consumed")
    for r in rows:
        level(db, r.variant_id, r.warehouse_id).on_hand += r.qty
        r.status = "restocked"
        record(db, r.variant_id, r.warehouse_id, "cancel_restock", r.qty, reference=order.number, actor_id=actor_id)
    db.flush()
    return len(rows)


def transfer(db: Session, variant_id: int, source: int, target: int, qty: int, note: str, actor_id: int) -> None:
    if source == target or qty <= 0:
        raise ApiError(422, "bad_transfer", "Choose two different warehouses and a quantity above zero.")
    for w in sorted((source, target)):  # lock in a fixed order
        level(db, variant_id, w)
    adjust(db, variant_id, source, -qty, kind="transfer_out", note=note, actor_id=actor_id)
    adjust(db, variant_id, target, qty, kind="transfer_in", note=note, actor_id=actor_id)


def extend_hold(db: Session, order: Order, minutes: int) -> None:
    db.execute(update(StockReservation).where(StockReservation.order_id == order.id, StockReservation.status == "held")
               .values(expires_at=utcnow() + timedelta(minutes=minutes)))
