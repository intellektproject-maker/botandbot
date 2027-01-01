from sqlalchemy import func, select

from app.models import Brand, ContentPage, Order, Product, ProductVariant, ProjectTemplate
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


def test_renaming_the_store_reaches_every_page_and_the_search_but_no_old_order(db, product, shopper):
    old = shopper.api("GET", "/store")["branding"]["name"]
    mine = product()
    db.get(Product, mine.product_id).description = f"<p>Packed by {old}.</p>"
    db.add(ContentPage(slug="rename-check", title=f"About {old}", body=f"<p>{old} sells parts.</p>", seo_description=old))
    db.add(Brand(name=f"{old} Labs", slug="rename-labs"))
    db.commit()
    order = shopper.buy(mine)
    try:
        run.rename_store(db, "Kestrelbots")
        page = shopper.api("GET", "/pages/rename-check")
        assert shopper.api("GET", "/store")["branding"]["name"] == "Kestrelbots"
        assert page["title"] == "About Kestrelbots" and old not in str(page)
        assert not db.scalar(select(func.count()).select_from(ContentPage).where(ContentPage.body.contains(old)))
        assert db.scalar(select(Brand.name).where(Brand.slug == "rename-labs")) == "Kestrelbots Labs"
        db.expire_all()
        assert db.get(Product, mine.product_id).description == "<p>Packed by Kestrelbots.</p>"
        assert mine.product_id in [p["id"] for p in shopper.api("GET", "/products?q=Kestrelbots")["items"]]
        assert db.scalar(select(Order.status).where(Order.number == order["order_number"])) == "confirmed"
    finally:
        run.rename_store(db, old, "Kestrelbots")  # the old name can also be given by hand
