"""Products in Excel: the empty form, the filled one, and both of them back in."""
import io
from decimal import Decimal

from conftest import count, levels
from openpyxl import Workbook, load_workbook
from sqlalchemy import select

from app.models import Brand, Product, ProductVariant, SpecDefinition
from app.services.product_sheet import COLUMNS

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def send(s, book_or_bytes, apply=False, status=200):
    data = book_or_bytes
    if isinstance(data, Workbook):
        buf = io.BytesIO()
        data.save(buf)
        data = buf.getvalue()
    return s.api("POST", f"/admin/products/import?apply={str(apply).lower()}", status, files={"file": ("p.xlsx", data, XLSX)})


def form(s, **params):
    r = s.request("GET", "/api/v1/admin/products/sheet", params=params)
    assert r.status_code == 200, r.text
    return r.content


def put(book, **values):
    ws = book["Products"]
    keys = {c.label: c.key for c in COLUMNS}
    head = [keys[c.value] for c in ws[1]]
    ws.append([values.pop(k, None) for k in head])
    assert not values, f"not in the form: {values}"


def find(db, sku):
    db.expire_all()
    return db.scalar(select(ProductVariant).where(ProductVariant.sku == sku))


def test_form_makes_a_complete_product(staff, shopper, db):
    s, n = staff(), next(count)
    book = load_workbook(io.BytesIO(form(s)))
    assert book.sheetnames == ["Products", "How to", "Lists"] and book["Products"].max_row == 1
    category = next(c.value for c in book["Lists"]["A"][1:] if "/" in c.value)
    put(book, sku=f"FORM-{n}", name="Distance sensor <b>", category=category, price=199, gst_rate="18%", sale_price=149.5, stock=12, brand=f"New maker {n}", hsn_code="90318000", short_description="Measures distance.", description="First line & more.\nSecond line.",
        specifications=f"Interface: UART; Echo {n}: 15 ms", package_contents="1 x sensor; 4 x wire", country_of_origin="China", manufacturer="Maker Ltd, Shenzhen", importer="Intellekt Genie, Coimbatore", net_quantity="1 piece", warranty="7 days", ship_weight_g=30, ship_length_cm=8.5,
        shipping_class="Standard", voltage="5 V", tags="distance; robot car", low_stock_threshold=3, cost_price=80, status="active")
    dry = send(s, book)
    assert dry["errors"] == [] and dry["created"] == 1 and dry["hints"] == [] and find(db, f"FORM-{n}") is None
    assert not db.scalar(select(Brand.id).where(Brand.name == f"New maker {n}")) and not db.scalar(select(SpecDefinition.id).where(SpecDefinition.label == f"Echo {n}"))  # a look changes nothing
    send(s, book, apply=True)
    v = find(db, f"FORM-{n}")
    p = v.product
    assert (v.price, v.sale_price, v.cost_price, v.low_stock_threshold, levels(db, v)[0]) == (199, Decimal("149.50"), 80, 3, 12)
    assert (p.brand.name, p.tax_class.rate, p.hsn_code, p.country_of_origin, p.importer, p.ship_weight_g, p.ship_length_cm, p.status) == (f"New maker {n}", 18, "90318000", "China", "Intellekt Genie, Coimbatore", 30, Decimal("8.5"), "active")
    assert p.description == "<p>First line &amp; more.</p><p>Second line.</p>" and p.package_contents == ["1 x sensor", "4 x wire"] and {t.name for t in p.tags} == {"distance", "robot car"}
    assert {x.definition.label: x.value for x in p.specs} == {"Interface": "UART", f"Echo {n}": "15 ms"} and p.published_at
    seen = shopper.api("GET", f"/products/{p.slug}")
    assert seen["price"] == "149.50" and seen["importer"].startswith("Intellekt")


def test_the_whole_catalogue_comes_back_unchanged(staff, db, product):
    s = staff()
    v = product(price=100, stock=4)
    p = db.get(Product, v.product_id)
    p.name, p.hsn_code, p.description, p.package_contents = "=1+1 board", "0902", "<h2>Text</h2>\n<p>One; two</p>", ["a; b", "c"]
    db.commit()
    full = s.api("GET", f"/admin/products/{p.id}")
    full["variants"].append({"sku": v.sku + "-RED", "price": "110", "title": "Red"})
    s.api("PUT", f"/admin/products/{p.id}", json=full)
    data = form(s, filled=True)
    r = send(s, data)
    assert r["rows"] > 5 and (r["errors"], r["changes"]) == ([], [])
    book = load_workbook(io.BytesIO(data))
    ws = book["Products"]
    col = {c.value: c.column for c in ws[1]}
    row = next(x for x in range(2, ws.max_row + 1) if ws.cell(x, col["SKU"]).value == v.sku)
    assert ws.cell(row, col["Name"]).value == "'=1+1 board" and ws.cell(row + 1, col["Name"]).value is None  # the second size has no copy of the name
    ws.cell(row, col["Name"]).value, ws.cell(row, col["Stock"]).value, ws.cell(row + 1, col["Price"]).value = "Better board", 9, 120
    r = send(s, book, apply=True)
    assert [(c["field"].split(" ")[0], c["to"]) for c in r["changes"]] == [("name", "Better board"), ("stock", "9"), ("price", "120.00")]
    assert find(db, v.sku).product.name == "Better board" and find(db, v.sku + "-RED").price == 120 and levels(db, v)[0] == 9


def test_clear_empties_and_an_empty_cell_does_not(staff, db, product):
    s, v = staff(), product(price=100, sale_price=80)
    p = db.get(Product, v.product_id)
    p.warranty, p.importer = "1 year", "Someone"
    db.commit()
    s.api("POST", "/admin/products/import?apply=true", files={"file": ("x.csv", f"SKU,Sale price,Warranty,Importer\n{v.sku},clear,,CLEAR\n".encode(), "text/csv")})
    v = find(db, v.sku)
    assert v.sale_price is None and v.product.warranty == "1 year" and v.product.importer == ""


def test_mistakes_are_explained_and_nothing_is_saved(staff, db, product):
    s, v, n = staff(), product(price=100), next(count)
    twin = product(price=100)
    twin.barcode = f"890{n:010d}"
    db.commit()
    text = "\n".join(["sku,name,category,price,gst_rate,hsn_code,specifications,shipping_class,ship_weight_g,barcode,stock", f"{v.sku},,,,,123,,,,,", f"A{n},Good name,Not a category,10,18,,,,,,", f"B{n},Good name,gps,10,17,,,,,,", f"C{n},Good name,gps,10,18,,no colon here,,,,",
                      f"D{n},Good name,gps,10,18,,,fragile,,,", f"E{n},Good name,gps,10,18,,,,0,,", f"F{n},Good name,gps,abc,18,,,,,,", f"G{n},Good name,gps,10,18,,,,,,-1", f"H{n},Good name,,10,18,,,,,,"])
    r = s.api("POST", "/admin/products/import", files={"file": ("x.csv", text.encode(), "text/csv")})
    said = {e["sku"]: e["message"] for e in r["errors"]}
    for sku, word in ((v.sku, "4, 6 or 8"), (f"A{n}", "no category"), (f"B{n}", "no GST rate of 17%"), (f"C{n}", "Name: value"), (f"D{n}", "lithium"), (f"E{n}", "between"), (f"F{n}", "not valid"), (f"G{n}", "between"), (f"H{n}", "needs a name")):
        assert word in said[sku], said[sku]
    assert [e["row"] for e in r["errors"]] == list(range(2, 11))
    s.api("POST", "/admin/products/import?apply=true", 422, files={"file": ("x.csv", text.encode(), "text/csv")})
    same = f"sku,barcode\n{v.sku},{twin.barcode}\n"
    assert "Row 2" in s.api("POST", "/admin/products/import?apply=true", 409, files={"file": ("x.csv", same.encode(), "text/csv")})["error"]["message"]
    assert find(db, v.sku).barcode is None and find(db, f"D{n}") is None


def test_hints_name_what_the_law_still_needs(staff, product, db):
    s, a, b = staff(), product(price=100), product(price=100)
    for v, origin, maker in ((a, "", ""), (b, "China", "Maker")):
        p = db.get(Product, v.product_id)
        p.country_of_origin, p.manufacturer, p.importer = origin, maker, ""
    db.commit()
    r = s.api("POST", "/admin/products/import", files={"file": ("x.csv", f"sku,price\n{a.sku},90\n{b.sku},90\n".encode(), "text/csv")})
    assert r["errors"] == [] and a.sku in r["hints"][0] and b.sku in r["hints"][1]


def test_who_may_use_the_file(staff, shopper):
    assert shopper.request("GET", "/api/v1/admin/products/sheet").status_code == 401
    assert staff("Support").request("GET", "/api/v1/admin/products/sheet").status_code == 403
    heads = [c.value for c in load_workbook(io.BytesIO(form(staff("Catalogue manager"))))["Products"][1]]
    assert "Name" in heads and "Cost price" not in heads


def test_many_new_products_and_two_rows_that_disagree(staff, db, product):
    s, n, v = staff(), next(count), product(price=100)
    rows = "\n".join(f"M{n}-{i},Part {i},gps,{10 + i},18" for i in range(300))
    r = s.api("POST", "/admin/products/import", files={"file": ("x.csv", f"sku,name,category,price,gst_rate\n{rows}\n".encode(), "text/csv")})
    assert (r["errors"], r["created"], r["change_count"]) == ([], 300, 300)
    full = s.api("GET", f"/admin/products/{v.product_id}")
    full["variants"].append({"sku": v.sku + "-B", "price": "110"})
    s.api("PUT", f"/admin/products/{v.product_id}", json=full)
    r = s.api("POST", "/admin/products/import", files={"file": ("x.csv", f"sku,name\n{v.sku},One name\n{v.sku}-B,Other name\n".encode(), "text/csv")})
    assert "two rows of the same product" in r["errors"][0]["message"]


def test_a_list_may_hold_parts_without_a_price_yet(staff, db):
    s, n = staff(), next(count)
    text = f"sku,name,category,price,gst_rate,stock\nW{n}-1,Waiting part,gps,,18,\nW{n}-2,Ready part,gps,50,18,4\n".encode()
    r = s.api("POST", "/admin/products/import?apply=true", files={"file": ("x.csv", text, "text/csv")})
    assert (r["created"], r["waiting"], r["errors"]) == (1, 1, []) and "1 new row has no price" in r["hints"][0]
    assert find(db, f"W{n}-1") is None and find(db, f"W{n}-2").price == 50
    half = f"sku,name,category,price,gst_rate,stock\nW{n}-3,Half a part,gps,,18,7\n".encode()  # stock without a price is a mistake, not a part for later
    assert s.api("POST", "/admin/products/import", files={"file": ("x.csv", half, "text/csv")})["errors"][0]["sku"] == f"W{n}-3"


def test_a_sample_becomes_the_owners_product(staff, db, product):
    s, rows = staff(), [product(price=100, stock=5) for _ in range(4)]
    for v in rows:
        db.get(Product, v.product_id).is_demo = True
    db.commit()
    same, price, stock, hand = rows
    text = f"sku,name,price,stock\n{same.sku},Same,100,5\n{price.sku},,120,\n{stock.sku},,,9\n".encode()
    s.api("POST", "/admin/products/import", files={"file": ("x.csv", text, "text/csv")})
    assert find(db, price.sku).product.is_demo  # a look changes nothing
    r = s.api("POST", "/admin/products/import?apply=true", files={"file": ("x.csv", text, "text/csv")})
    assert [c["sku"] for c in r["changes"] if c["field"] == "sample product"] == [price.sku, stock.sku]
    assert [find(db, v.sku).product.is_demo for v in rows] == [True, False, False, True]
    full = s.api("GET", f"/admin/products/{hand.product_id}")
    s.api("PUT", f"/admin/products/{hand.product_id}", json=full)
    assert find(db, hand.sku).product.is_demo
    s.api("PUT", f"/admin/products/{hand.product_id}", json=full | {"is_demo": False})
    s.api("PUT", f"/admin/products/{hand.product_id}", json=full)  # an old window cannot turn it back
    assert not find(db, hand.sku).product.is_demo
