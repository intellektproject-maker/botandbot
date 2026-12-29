from decimal import Decimal

from conftest import count, warehouse
from sqlalchemy import select

from app.models import Product, ProductVariant
from app.services import inventory


def names(shopper, q: str, **kw) -> list[str]:
    return [i["name"] for i in shopper.api("GET", "/search", params={"q": q, **kw})["items"]]


def test_natural_language_search(shopper):
    assert "ESP32" in names(shopper, "ESP32 with Wi-Fi and Bluetooth")[0]
    assert any("motor" in n.lower() for n in names(shopper, "12V motor for a small robot")[:2])
    assert "ultrasonic" in names(shopper, "Sensor to detect obstacles")[0]
    kits = shopper.api("GET", "/search", params={"q": "Arduino kit below ₹1,500"})["items"]
    assert kits and all(Decimal(str(i["price"])) <= 1500 for i in kits) and kits[0]["kind"] == "kit"


def test_search_by_sku_model_typo_and_nonsense(shopper):
    assert names(shopper, "BRD-UNO-R3")[0].startswith("Uno R3")
    assert "L298N" in names(shopper, "L298N")[0]
    assert "ultrasonic" in names(shopper, "ultrsonic senser")[0]
    assert names(shopper, "qqqqzzzz") == []


def test_search_input_is_data_not_sql(shopper):
    for q in ("'; DROP TABLE products; --", "a & | ! ( ) :*", "%_\\", "\x00abc", "🙂" * 50):
        assert shopper.get("/api/v1/search", params={"q": q}).status_code in (200, 422)


def test_filters_and_sort(shopper):
    d = shopper.api("GET", "/products", params={"category": "sensors", "sort": "price_asc", "per_page": 40})
    prices = [Decimal(str(i["price"])) for i in d["items"]]
    assert prices == sorted(prices) and d["total"] >= 15
    assert d["facets"]["specs"] and d["facets"]["price"]["max"] > d["facets"]["price"]["min"]
    d = shopper.api("GET", "/products", params={"brand": "raspberry-pi"})
    assert {i["brand"] for i in d["items"]} == {"Raspberry Pi"}


def test_suggestions(shopper):
    d = shopper.api("GET", "/search/suggest", params={"q": "ardu"})
    assert d["products"] or d["categories"]


def test_product_page_never_shows_cost_price(shopper):
    r = shopper.get("/api/v1/products/uno-r3-compatible-board")
    assert r.status_code == 200 and "cost" not in r.text
    assert "cost_price" not in shopper.get("/api/v1/home").text


def test_draft_products_are_hidden(shopper, product, db):
    v = product()
    p = db.get(Product, v.product_id)
    p.status = "draft"
    db.commit()
    shopper.api("GET", f"/products/{p.slug}", 404)
    shopper.add(v, expect=404)


def test_kit_price_and_stock_come_from_parts(shopper, db):
    kit = shopper.api("GET", "/products/line-follower-robot-kit")
    parts = kit["kit"]["items"]
    total = sum(Decimal(str(i["price"])) * i["qty"] for i in parts if not i["is_optional"])
    assert abs(Decimal(str(kit["price"])) - total * Decimal("0.9")) <= 1
    motor = db.scalar(select(ProductVariant).where(ProductVariant.sku == "SEN-LINE5"))
    from app.services.catalog import stock_map
    free = stock_map(db, [motor.id])[motor.id]
    cbe = warehouse(db).id
    from app.models import InventoryLevel
    for lv in db.scalars(select(InventoryLevel).where(InventoryLevel.variant_id == motor.id)):
        inventory.adjust(db, motor.id, lv.warehouse_id, -lv.on_hand)
    db.commit()
    assert shopper.api("GET", "/products/line-follower-robot-kit")["variants"][0]["stock"] == 0
    kid = kit["variants"][0]["id"]
    shopper.api("POST", "/cart/items", 409, json={"variant_id": kid, "qty": 1})
    inventory.adjust(db, motor.id, cbe, free)
    db.commit()
    shopper.api("POST", "/cart/items", 200, json={"variant_id": kid, "qty": 1})


def test_reviews_need_moderation_and_a_real_buyer(customer, staff, product):
    v = product(stock=5)
    slug = v.product.slug
    c = customer()
    c.api("POST", f"/products/{slug}/reviews", None, json={"rating": 5, "title": "Good", "body": "Works <script>alert(1)</script>"})
    assert c.api("GET", f"/products/{slug}/reviews")["items"] == []
    s = staff("Support")
    row = next(r for r in s.api("GET", "/admin/reviews")["items"] if r["slug"] == slug)
    assert row["verified"] is False
    s.api("PUT", f"/admin/reviews/{row['id']}", json={"status": "approved"})
    assert len(c.api("GET", f"/products/{slug}/reviews")["items"]) == 1


def test_review_images_must_be_our_uploads(customer, product):
    v = product()
    customer().api("POST", f"/products/{v.product.slug}/reviews", 422, json={"rating": 5, "body": "x", "images": ["https://evil.example/track.png"]})


def test_uploads_are_reencoded_and_checked(customer):
    import io

    from PIL import Image
    c = customer()
    c.api("POST", "/uploads/review-image", 415, files={"file": ("x.png", b"<svg onload=alert(1)>", "image/png")})
    buf = io.BytesIO()
    Image.new("RGB", (50, 50), "red").save(buf, "PNG")
    url = c.api("POST", "/uploads/review-image", files={"file": ("x.png", buf.getvalue() + b"<?php evil", "image/png")})["url"]
    r = c.get(url)
    assert r.status_code == 200 and r.content[:4] == b"RIFF" and b"evil" not in r.content


def test_stock_alert_is_sent_once(shopper, product, db):
    from app.models import Notification
    from app.workers.jobs import back_in_stock
    v = product(stock=0)
    mail = f"wait{next(count)}@example.com"
    shopper.api("POST", "/stock-alerts", 201, json={"variant_id": v.id, "email": mail})
    back_in_stock()
    assert not db.scalar(select(Notification.id).where(Notification.recipient == mail))
    inventory.adjust(db, v.id, warehouse(db).id, 5)
    db.commit()
    back_in_stock()
    back_in_stock()
    assert len(db.scalars(select(Notification).where(Notification.recipient == mail)).all()) == 1


def test_bom_match(shopper):
    d = shopper.api("POST", "/bom/match", json={"text": "2 x BO gear motor\nHC-SR04, 3\nunobtainium flux capacitor 9"})
    assert "HC-SR04" in str(d)


def test_admin_product_list_shows_what_a_kit_costs(shopper, staff):
    rows = staff().api("GET", "/admin/products", params={"kind": "kit"})["items"]
    assert rows
    for r in rows[:3]:
        assert Decimal(r["price"]) == Decimal(shopper.api("GET", f"/products/{r['slug']}")["price"]) > 0
