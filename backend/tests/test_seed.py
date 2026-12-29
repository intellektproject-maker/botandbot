from sqlalchemy import func, select

from app.models import Order, Product, ProductVariant, ProjectTemplate
from app.seed import run


def totals(db):
    db.expire_all()
    return [db.scalar(select(func.count()).select_from(m)) for m in (Product, ProductVariant, ProjectTemplate)]


def test_seeding_twice_changes_nothing(db):
    before = totals(db)
    run.base(db)
    run.demo(db)
    assert totals(db) == before


def test_removing_demo_data_keeps_real_products_and_orders(db, product, shopper):
    mine = product()
    order = shopper.buy(mine)
    run.remove_demo(db)
    db.expire_all()
    assert not db.scalar(select(func.count()).select_from(Product).where(Product.is_demo, Product.status == "active"))
    assert db.get(Product, mine.product_id).status == "active"
    project = shopper.api("GET", "/projects/line-follower-robot")
    assert project["required"] == [] and any("Uno R3" in m["name"] for m in project["missing"])  # still useful, only without prices
    assert db.scalar(select(Order.status).where(Order.number == order["order_number"])) == "confirmed"
    assert shopper.api("GET", "/store")["demo"]["is_demo_catalogue"] is False


def test_create_admin_prints_a_one_time_link(db, capsys):
    run.create_admin(db, "New.Owner@example.com")
    out = capsys.readouterr().out
    assert "/reset-password?token=" in out and "password_hash" not in out
