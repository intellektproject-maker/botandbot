"""Products in Excel: an empty form with drop-down lists, the whole catalogue for editing, and the import of both.
An import is all or nothing. An empty cell changes nothing, and the word "clear" empties a field."""
import csv
import hashlib
import html
import io
import re
import zipfile
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from ..errors import ApiError
from ..models import (
    Brand,
    Category,
    InventoryLevel,
    Product,
    ProductSpec,
    ProductVariant,
    SpecDefinition,
    Tag,
    TaxClass,
    User,
    Warehouse,
    utcnow,
)
from ..security.core import audit
from . import catalog, clean, inventory, search
from .reports import safe_cell


@dataclass(frozen=True)
class Column:
    key: str
    label: str
    help: str
    kind: str = "text"  # text | money | number | special
    size: int = 0  # longest text
    width: int = 16
    needed: bool = False
    on: str = "product"  # which row of the database holds it


COLUMNS = [
    Column("sku", "SKU", "Your own code for the item. The store finds the product by it, or makes a new one.", "special", 60, 18, True),
    Column("name", "Name", "What shoppers see, for example: HC-SR04 ultrasonic distance sensor.", size=200, width=38, needed=True),
    Column("category", "Category", "Choose from the list.", "special", width=34, needed=True),
    Column("price", "Price", "Regular price in rupees, with GST.", "money", needed=True, on="variant", width=11),
    Column("gst_rate", "GST rate", "Choose from the list. Ask your accountant if you are not sure.", "special", width=10, needed=True),
    Column("sale_price", "Sale price", "Only when it is on offer. Type clear to end the offer.", "money", on="variant", width=11),
    Column("stock", "Stock", "How many you have on the shelf.", "special", width=9),
    Column("brand", "Brand", "A new name makes a new brand.", "special", 100, 16),
    Column("hsn_code", "HSN code", "4, 6 or 8 digits.", size=8, width=11),
    Column("short_description", "Short description", "One or two sentences for lists and search.", size=400, width=44),
    Column("description", "Description", "The full text. A new line makes a new paragraph.", "special", 60000, 50),
    Column("specifications", "Specifications", "Name: value, with ; between them. Example: Interface: UART; Range: 2 to 400 cm", "special", 5000, 40),
    Column("package_contents", "In the box", "With ; between the items.", "special", 3000, 28),
    Column("country_of_origin", "Country of origin", "Where it was made. The law asks for it.", size=60, width=17),
    Column("manufacturer", "Manufacturer", "Name and address. The law asks for it.", size=1000, width=32),
    Column("importer", "Importer", "Name and address, for goods from abroad. The law asks for it.", size=1000, width=32),
    Column("net_quantity", "Net quantity", "For example: 1 piece, or pack of 10.", size=60, width=14),
    Column("warranty", "Warranty", "For example: 6 months against making faults.", size=300, width=22),
    Column("ship_weight_g", "Packed weight (g)", "In grams, with the packing. Delivery is worked out from it.", "number", width=12),
    Column("ship_length_cm", "Packed length (cm)", "In centimetres.", "money", width=12),
    Column("ship_width_cm", "Packed width (cm)", "In centimetres.", "money", width=12),
    Column("ship_height_cm", "Packed height (cm)", "In centimetres.", "money", width=12),
    Column("shipping_class", "Delivery class", "standard, lithium (batteries: road only) or hazardous.", size=20, width=13),
    Column("model_number", "Model number", "The maker's own number.", size=80),
    Column("voltage", "Voltage", "For the filters, for example 5 V.", size=60, width=12),
    Column("current", "Current", "For the filters, for example 15 mA.", size=60, width=12),
    Column("tags", "Tags", "Extra search words, with ; between them.", "special", 500, 24),
    Column("video_url", "Video link", "A YouTube address.", size=500, width=22),
    Column("barcode", "Barcode", "The number under the bars.", size=60, on="variant"),
    Column("low_stock_threshold", "Low stock warning", "Warn me at this number.", "number", on="variant", width=11),
    Column("cost_price", "Cost price", "What you pay. Customers never see it.", "money", on="variant", width=11),
    Column("status", "Status", "draft (hidden), active (on sale) or archived. New products start as draft.", size=12, width=10),
]
KEYS = {c.key: c for c in COLUMNS}
CHOICES = {"status": ("draft", "active", "archived"), "shipping_class": ("standard", "lithium", "hazardous")}
LIMITS = {"ship_weight_g": (1, 100000), "ship_length_cm": (Decimal("0.1"), 300), "ship_width_cm": (Decimal("0.1"), 300), "ship_height_cm": (Decimal("0.1"), 300), "low_stock_threshold": (0, 1_000_000), "stock": (0, 1_000_000)}
CLEAR = "clear"
MAX_ROWS = 5000
MAX_CELL = 32000  # Excel holds 32,767 characters in a cell


def _plain(label: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", label.lower()).strip("_")


ALIASES = {_plain(c.label): c.key for c in COLUMNS} | {c.key: c.key for c in COLUMNS}


# --- reading -------------------------------------------------------------------------------------------------------
def read(name: str, data: bytes) -> list[dict[str, str]]:
    if len(data) > 8 * 1024 * 1024:
        raise ApiError(413, "too_large", "Files can be up to 8 MB.")
    try:
        if name.lower().endswith(".xlsx"):
            from openpyxl import load_workbook
            if sum(i.file_size for i in zipfile.ZipFile(io.BytesIO(data)).infolist()) > 120 * 1024 * 1024:  # a small file can unpack to fill the memory
                raise ApiError(413, "too_large", "That workbook is too large when opened. Split it into smaller files.")
            book = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
            grid = [list(r) for r in (book["Products"] if "Products" in book.sheetnames else book.active).iter_rows(values_only=True)]
        else:
            grid = list(csv.reader(io.StringIO(data.decode("utf-8-sig"))))
    except ApiError:
        raise
    except Exception as e:
        raise ApiError(415, "bad_file", "That file could not be read. Use CSV (UTF-8) or .xlsx.") from e
    if not grid:
        raise ApiError(422, "empty", "That file is empty.")
    head = [ALIASES.get(_plain(str(h or "")), "") for h in grid[0]]
    if "sku" not in head:
        raise ApiError(422, "no_sku", "The first row must have the column names, including “SKU”.")
    if len(grid) > MAX_ROWS + 1:
        raise ApiError(422, "too_many", f"One file can hold {MAX_ROWS:,} rows. Split it into smaller files.")

    def text(c: Any) -> str:
        if c is None:
            return ""
        if isinstance(c, float) and c.is_integer():
            c = int(c)  # Excel keeps 9026 as 9026.0
        s = str(c).strip()
        return s[1:] if s[:1] == "'" and s[1:2] in tuple("=+-@") else s  # our own export writes it like this, so that Excel does not run it
    return [{h: text(c) for h, c in zip(head, r, strict=False) if h} | {"_row": str(n)} for n, r in enumerate(grid[1:], 2) if any(c not in (None, "") for c in r)]


def _money(value: str) -> Decimal:
    n = Decimal(value.replace(",", "").replace("₹", "").replace("%", "").strip())
    if not n.is_finite():
        raise InvalidOperation
    return n


def _number(col: Column, value: str) -> Any:
    n = _money(value)
    low, high = LIMITS.get(col.key, (0, 10_000_000))
    if not low <= n <= high:
        raise ValueError(f"{col.label} must be between {low} and {high}")
    return int(n) if col.kind == "number" or col.key == "stock" else n.quantize(Decimal("0.1") if col.key.startswith("ship_") else Decimal("0.01"))


def _pieces(value: str) -> list[str]:
    return list(dict.fromkeys(x.strip() for x in re.split(r"[;\n]", value) if x.strip()))


def _description(value: str) -> str:
    if re.search(r"</?[a-z][^>]*>", value, re.I):
        return clean.html(value)
    return "".join(f"<p>{html.escape(x.strip(), quote=False)}</p>" for x in value.splitlines() if x.strip())


def _lines(value: str) -> list[str]:
    return [x.strip() for x in value.splitlines() if x.strip()]  # Excel changes line ends and trims


class Sheet:
    """One import. Collects changes, problems and hints, and saves only when asked to and when nothing is wrong."""

    def __init__(self, db: Session, user: User, rows: list[dict[str, str]], warehouse_id: int | None, apply: bool) -> None:
        self.db, self.user, self.rows, self.apply = db, user, rows, apply
        self.may = user.permission_codes
        self.changes: list[dict[str, Any]] = []
        self.errors: list[dict[str, Any]] = []
        self.touched: dict[int, Product] = {}
        self.created = self.waiting = 0
        self.given: dict[tuple[int, str], str] = {}
        self.no_origin: list[str] = []
        self.no_importer: list[str] = []
        tree = catalog.category_tree(db)

        def path(c: Category) -> str:
            return f"{path(tree[c.parent_id])} / {c.name}" if c.parent_id in tree else c.name
        self.categories: dict[str, Category | None] = {}
        for c in tree.values():
            for k in (c.name.lower(), path(c).lower()):  # a name that two categories share needs its full path
                self.categories[k] = None if k in self.categories and self.categories[k] is not c else c
        self.categories |= {c.slug: c for c in tree.values()}
        self.paths = {path(c): c for c in tree.values()}
        self.taxes = {t.rate: t for t in db.scalars(select(TaxClass))}
        self.brands = {b.name.lower(): b for b in db.scalars(select(Brand))}
        self.definitions = {}
        for d in db.scalars(select(SpecDefinition).order_by(SpecDefinition.id.desc())):
            self.definitions[d.label.lower()] = self.definitions[d.key.lower()] = d
        self.tags = {t.slug: t for t in db.scalars(select(Tag))}
        self.house = db.get(Warehouse, warehouse_id) if warehouse_id else db.scalar(select(Warehouse).where(Warehouse.is_active).order_by(Warehouse.priority.desc()))
        if not self.house and any(r.get("stock") for r in rows):
            raise ApiError(422, "no_warehouse", "Add a warehouse first, or leave the stock column out.")
        skus = [r["sku"].lower() for r in rows]
        self.found = {v.sku.lower(): v for v in db.scalars(select(ProductVariant).where(func.lower(ProductVariant.sku).in_(skus)).options(selectinload(ProductVariant.product).selectinload(Product.specs), selectinload(ProductVariant.product).selectinload(Product.tags)))}
        levels = db.scalars(select(InventoryLevel).where(InventoryLevel.variant_id.in_([v.id for v in self.found.values()]), InventoryLevel.warehouse_id == self.house.id)) if self.house else []
        self.stock = {x.variant_id: x.on_hand for x in levels}

    def note(self, sku: str, field: str, old: Any, new: Any) -> None:
        self.changes.append({"sku": sku, "field": field, "from": str(old if old is not None else "")[:200], "to": str(new if new is not None else "")[:200]})

    def run(self) -> dict[str, Any]:
        seen: set[str] = set()
        for r in self.rows:
            sku = r["sku"]
            try:
                if not sku or len(sku) > 60:
                    raise ValueError("the SKU is empty or longer than 60 characters")
                if sku.lower() in seen:
                    raise ValueError("this SKU is in the file twice")
                seen.add(sku.lower())
                if sku.lower() not in self.found and r.get("name") and not any(r.get(k) for k in ("price", "sale_price", "stock", "cost_price")):
                    self.waiting += 1  # a list can hold parts that the owner does not sell, or not yet
                    continue
                self.row(sku, r)
            except IntegrityError as e:
                self.db.rollback()
                raise ApiError(409, "conflict", f"Nothing was changed. Row {r['_row']} uses a barcode or web address that another product has.") from e
            except (ValueError, InvalidOperation, ApiError) as e:
                self.errors.append({"row": int(r["_row"]), "sku": sku, "message": e.message if isinstance(e, ApiError) else str(e) if type(e) is ValueError else "a number is not valid"})
        if self.apply:
            self.save()
        hints = []
        if self.waiting:
            hints.append(f"{self.waiting} new {'row has' if self.waiting == 1 else 'rows have'} no price and no stock yet, so {'it is' if self.waiting == 1 else 'they are'} left out. Fill them in and import the file again at any time.")
        for skus, some, one in ((self.no_origin, "products have no country of origin or manufacturer yet", "product has no country of origin or manufacturer yet"), (self.no_importer, "products come from abroad and have no importer yet", "product comes from abroad and has no importer yet")):
            if skus:
                hints.append(f"{len(skus)} {one if len(skus) == 1 else some}: {', '.join(skus[:5])}{' and more' if len(skus) > 5 else ''}. You can save now, but the law asks for it before you sell.")
        return {"applied": self.apply, "rows": len(self.rows), "created": self.created, "waiting": self.waiting, "changes": self.changes[:300], "change_count": len(self.changes), "errors": self.errors[:100], "hints": hints}

    def save(self) -> None:
        if self.errors:
            self.db.rollback()
            raise ApiError(422, "import_errors", f"Nothing was changed. Fix {len(self.errors)} rows first.", self.errors[:100])
        try:
            self.db.flush()
            for p in self.touched.values():
                search.reindex(self.db, p)
            audit(self.db, self.user, "product.import", "product", "", {"rows": len(self.rows), "changes": len(self.changes), "created": self.created})
            self.db.commit()
        except IntegrityError as e:
            self.db.rollback()
            raise ApiError(409, "conflict", "Nothing was changed. Two rows share a SKU, barcode or web address.") from e

    def row(self, sku: str, r: dict[str, str]) -> None:
        v = self.found.get(sku.lower())
        category = self.category(r["category"]) if r.get("category") else None
        tax = self.tax(r["gst_rate"]) if r.get("gst_rate") else None
        new = v is None
        if new:
            if not (r.get("name") and category and r.get("price") and tax):
                raise ValueError("a new product needs a name, a category, a price and a GST rate")
            self.created += 1
            self.note(sku, "new product", "", r["name"])
            p = Product(name=r["name"][:200], slug=clean.slugify(f"{r['name']}-{sku}"), category_id=category.id, tax_class_id=tax.id, status="draft", variants=[ProductVariant(sku=sku, price=_money(r["price"]))])
            for c in COLUMNS:  # the defaults of the table exist only after a save, and the checks below compare with them
                if c.on == "product" and c.kind == "text" and hasattr(p, c.key) and getattr(p, c.key) is None:
                    setattr(p, c.key, "standard" if c.key == "shipping_class" else None if c.key == "video_url" else "")
            p.description, p.package_contents = "", []
            v = p.variants[0]
            if self.apply:
                self.db.add(p)
        p = v.product
        for c in COLUMNS:  # sizes and colours of one product stand on rows of their own
            if p.id and r.get(c.key) and c.on == "product" and c.key not in ("sku", "stock") and self.given.setdefault((p.id, c.key), r[c.key]) != r[c.key]:
                raise ValueError(f"{c.label} is different on two rows of the same product. Fill it in on one row only")
        before = (v.price, self.stock.get(v.id, 0) if v.id else 0)
        quiet = new  # a new product is one line in the list of changes, not twenty
        if category and p.category_id != category.id:
            self.set(sku, p, "category_id", category.id, "category", p.category.name, category.name, quiet)
        if tax and p.tax_class_id != tax.id:
            self.set(sku, p, "tax_class_id", tax.id, "gst_rate", p.tax_class.rate, tax.rate, quiet)
        for c in COLUMNS:
            raw = r.get(c.key, "")
            if not raw or c.key in ("sku", "category", "gst_rate", "stock"):
                continue
            if c.size and len(raw) > c.size:
                raise ValueError(f"{c.label} can have up to {c.size} characters")
            empty = raw.lower() == CLEAR
            if c.key in ("brand", "description", "specifications", "package_contents", "tags"):
                getattr(self, f"take_{c.key}")(sku, p, "" if empty else raw, quiet)
                continue
            if c.key == "cost_price" and "costs.view" not in self.may:
                raise ValueError("your role cannot change cost prices")
            if empty and (c.key in ("sku", "name", "price", "status", "shipping_class") or c.key in LIMITS):
                raise ValueError(f"{c.label} cannot be empty")
            value: Any = (None if c.kind != "text" or c.key in ("barcode", "video_url") else "") if empty else raw if c.kind == "text" else _number(c, raw)
            if c.key in CHOICES:
                value = raw.lower()
                if value not in CHOICES[c.key]:
                    raise ValueError(f"{c.label} must be {', '.join(CHOICES[c.key][:-1])} or {CHOICES[c.key][-1]}")
            if c.key == "hsn_code" and value and not re.fullmatch(r"\d{4}|\d{6}|\d{8}", value):
                raise ValueError("the HSN code has 4, 6 or 8 digits. If Excel removed a zero in front, format the column as text")
            if c.key == "video_url" and value and not value.startswith(("https://", "http://")):
                raise ValueError("the video link must start with https://")
            target = v if c.on == "variant" else p
            if getattr(target, c.key) != value:
                self.set(sku, target, c.key, value, c.key, getattr(target, c.key), value, quiet)
                if c.key == "status" and value == "active" and not p.published_at and self.apply:
                    p.published_at = utcnow()
        price, sale = _money(r["price"]) if r.get("price") else v.price, v.sale_price
        if r.get("sale_price"):
            sale = None if r["sale_price"].lower() == CLEAR else _money(r["sale_price"])
        if price < 0 or (sale is not None and (sale > price or sale < 0)):
            raise ValueError("the sale price is above the regular price" if r.get("sale_price") else f"the store has a sale price of {sale} for it, which is above this price. Fill in a new Sale price, or type clear there")
        if self.apply:
            self.db.flush()
            self.touched[p.id], self.found[sku.lower()] = p, v
        if r.get("stock"):
            if p.kind == "kit":
                raise ValueError("a kit has no stock of its own. It is counted from its parts")
            self.count(sku, v, _number(KEYS["stock"], r["stock"]), quiet)
        if p.is_demo and not new and ((r.get("price") and price != before[0]) or (r.get("stock") and p.kind != "kit" and _number(KEYS["stock"], r["stock"]) != before[1])):
            self.set(sku, p, "is_demo", False, "sample product", "yes", "no, it is yours now")
        after = {k: r.get(k) or getattr(p, k) or "" for k in ("country_of_origin", "manufacturer", "importer")}
        if not after["country_of_origin"] or not after["manufacturer"]:
            self.no_origin.append(sku)
        elif after["country_of_origin"].lower() not in ("india", "bharat") and not after["importer"]:
            self.no_importer.append(sku)

    def set(self, sku: str, target: Any, key: str, value: Any, field: str, old: Any, new: Any, quiet: bool = False) -> None:
        if not quiet:
            self.note(sku, field, old, new)
        if self.apply or quiet:  # a new product that is not saved yet belongs to nobody, so filling it in is safe
            setattr(target, key, value)

    def category(self, name: str) -> Category:
        c = self.categories.get(name.strip().lower())
        if not c:
            raise ValueError(f"there is no category “{name[:60]}”, or two have this name. Choose it from the list in the Excel form")
        return c

    def tax(self, value: str) -> TaxClass:
        rate = _money(value)
        if "%" not in value and 0 < rate < 1 and rate not in self.taxes:
            rate *= 100  # Excel keeps 18% as 0.18
        t = self.taxes.get(rate)
        if not t:
            raise ValueError(f"there is no GST rate of {rate.normalize():f}% in the store. It has {', '.join(f'{x.normalize():f}' for x in sorted(self.taxes))}")
        return t

    def count(self, sku: str, v: ProductVariant, n: int, quiet: bool) -> None:
        if "inventory.manage" not in self.may:
            raise ValueError("your role cannot change stock")
        old = self.stock.get(v.id, 0) if v.id else 0
        if old != n:
            if not quiet:
                self.note(sku, f"stock ({self.house.code})", old, n)
            if self.apply:
                inventory.adjust(self.db, v.id, self.house.id, n - old, kind="import", note="Bulk import", actor_id=self.user.id)

    def take_brand(self, sku: str, p: Product, value: str, quiet: bool) -> None:
        b = self.brands.get(value.lower()) if value else None
        if value and not b:
            b = Brand(name=value, slug=clean.slugify(value)[:110])
            self.brands[value.lower()] = b
            self.note(sku, "new brand", "", value)
            if self.apply:
                self.db.add(b)
                self.db.flush()
        if (p.brand.name.lower() if p.brand else "") != value.lower():
            if not quiet:
                self.note(sku, "brand", p.brand.name if p.brand else "", value)
            if self.apply:
                p.brand = b

    def take_description(self, sku: str, p: Product, value: str, quiet: bool) -> None:
        new = _description(value)
        if _lines(new) != _lines(p.description or ""):
            self.set(sku, p, "description", new, "description", re.sub("<[^>]+>", " ", p.description or ""), re.sub("<[^>]+>", " ", new), quiet)

    def take_package_contents(self, sku: str, p: Product, value: str, quiet: bool) -> None:
        new = _pieces(value)
        if new != list(p.package_contents or []):
            self.set(sku, p, "package_contents", new, "package_contents", "; ".join(p.package_contents or []), "; ".join(new), quiet)

    def take_specifications(self, sku: str, p: Product, value: str, quiet: bool) -> None:
        new: dict[str, tuple[SpecDefinition, str]] = {}
        for piece in _pieces(value):
            label, colon, text = piece.partition(":")
            label, text = label.strip(), text.strip()
            if not colon or not label or not text:
                raise ValueError(f"write specifications as Name: value, with ; between them. This part is not clear: {piece[:60]}")
            if len(label) > 60 or len(text) > 300:
                raise ValueError(f"this specification is too long: {piece[:60]}")
            d = self.definitions.get(label.lower())
            if not d:
                key = _plain(label)[:60] or f"spec_{hashlib.sha256(label.encode()).hexdigest()[:10]}"  # a Tamil name has no Latin letters
                d = self.definitions.get(key) or SpecDefinition(key=key, label=label, group="General", category_slugs=[])
                if d.id is None and key not in self.definitions:
                    self.note(sku, "new specification", "", label)
                    if self.apply:
                        self.db.add(d)
                        self.db.flush()
                self.definitions[label.lower()] = self.definitions[key] = d
            new[d.key] = (d, text)
        old = {s.definition.key: s for s in p.specs}
        if {k: t for k, (_, t) in new.items()} == {k: s.value for k, s in old.items()}:
            return
        if not quiet:
            self.note(sku, "specifications", "; ".join(f"{s.definition.label}: {s.value}" for s in old.values()), "; ".join(f"{d.label}: {t}" for d, t in new.values()))
        if self.apply:
            rows = []
            for k, (d, text) in new.items():
                s = old.get(k) or ProductSpec(definition_id=d.id, definition=d)
                s.value = text
                s.numeric_value = None
                if d.data_type == "number" and (m := re.match(r"-?[\d,]+(\.\d+)?", text)):
                    s.numeric_value = Decimal(m[0].replace(",", ""))
                rows.append(s)
            p.specs[:] = rows

    def tags_of(self, names: list[str]) -> list[Tag]:
        out = []
        for name in names:
            slug = clean.slugify(name)[:80]
            if slug not in self.tags:
                self.tags[slug] = Tag(name=name[:60], slug=slug)
                self.db.add(self.tags[slug])
            if self.tags[slug] not in out:
                out.append(self.tags[slug])
        return out

    def take_tags(self, sku: str, p: Product, value: str, quiet: bool) -> None:
        names = _pieces(value)
        if {clean.slugify(x)[:80] for x in names} != {t.slug for t in p.tags}:
            if not quiet:
                self.note(sku, "tags", "; ".join(t.name for t in p.tags), "; ".join(names))
            if self.apply:
                p.tags[:] = self.tags_of(names)


# --- writing -------------------------------------------------------------------------------------------------------
def _styles() -> dict[str, Any]:
    from openpyxl.styles import Alignment, Font, PatternFill
    return {"head": Font(name="Calibri", bold=True, color="FFFFFF"), "bold": Font(name="Calibri", bold=True), "title": Font(name="Calibri", bold=True, size=16), "wrap": Alignment(horizontal="left", wrap_text=True, vertical="top"), "mid": Alignment(wrap_text=True, vertical="center"),
            "needed": PatternFill("solid", fgColor="0B1F3A"), "law": PatternFill("solid", fgColor="8A4B00"), "other": PatternFill("solid", fgColor="4A5568")}


LAW = {"country_of_origin", "manufacturer", "importer", "net_quantity", "hsn_code"}
EXAMPLE = {"sku": "BB-SEN-001", "name": "HC-SR04 ultrasonic distance sensor", "price": 99, "gst_rate": 18, "sale_price": 79, "stock": 40, "brand": "Generic", "hsn_code": "90318000", "short_description": "Measures distance from 2 cm to 400 cm with sound. Works with Arduino and ESP32.",
           "description": "Sends a short sound and measures how long the echo takes.\nConnect VCC, Trig, Echo and GND.", "specifications": "Interface: Digital; Range: 2 to 400 cm", "package_contents": "1 x sensor module", "country_of_origin": "China", "manufacturer": "Name and full address of the maker",
           "importer": "Name and full address of the importer", "net_quantity": "1 piece", "warranty": "7 days against making faults", "ship_weight_g": 30, "ship_length_cm": 8, "ship_width_cm": 5, "ship_height_cm": 3, "shipping_class": "standard", "voltage": "5 V", "current": "15 mA", "tags": "distance; obstacle; robot car",
           "low_stock_threshold": 5, "cost_price": 45, "status": "draft"}


def write(db: Session, user: User, filled: bool, category_id: int | None = None) -> bytes:
    """The form for new products, or every product with its present values, ready to be changed and imported again."""
    from openpyxl import Workbook
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.datavalidation import DataValidation
    sheet = Sheet(db, user, [], None, False)
    cols = [c for c in COLUMNS if (c.key != "cost_price" or "costs.view" in user.permission_codes) and (c.key != "stock" or "inventory.manage" in user.permission_codes)]
    st = _styles()
    book = Workbook()
    ws, how, lists = book.active, book.create_sheet("How to"), book.create_sheet("Lists")
    ws.title = "Products"
    ws.append([c.label for c in cols])
    ws.row_dimensions[1].height = 32
    ws.freeze_panes = "C2"
    paths = sorted(sheet.paths)
    example = next((p for p in paths if "distance" in p.lower()), paths[0] if paths else "")
    choices = {"category": paths, "gst_rate": [float(x) for x in sorted(sheet.taxes)], "brand": sorted((b.name for b in sheet.brands.values()), key=str.lower), "shipping_class": list(CHOICES["shipping_class"]), "status": list(CHOICES["status"])}
    for n, (key, values) in enumerate(choices.items(), 1):
        letter = get_column_letter(n)
        lists.cell(1, n, KEYS[key].label).font = st["bold"]
        lists.column_dimensions[letter].width = KEYS[key].width
        for row, value in enumerate(values, 2):
            lists.cell(row, n, safe_cell(value))
        if values and key in {c.key for c in cols}:
            rule = DataValidation(type="list", formula1=f"Lists!${letter}$2:${letter}${len(values) + 1}", allow_blank=True, showErrorMessage=key != "brand", errorTitle=KEYS[key].label, error="Choose a value from the list.")
            at = get_column_letter([c.key for c in cols].index(key) + 1)
            rule.add(f"{at}2:{at}{MAX_ROWS + 1}")
            ws.add_data_validation(rule)
    for n, c in enumerate(cols, 1):
        cell, side = ws.cell(1, n), ws.column_dimensions[get_column_letter(n)]
        cell.font, cell.alignment, cell.fill = st["head"], st["mid"], st["needed" if c.needed else "law" if c.key in LAW else "other"]
        side.width = c.width
        if c.key in ("sku", "hsn_code", "barcode", "model_number"):
            side.number_format = "@"  # keeps a zero in front
    if filled:
        _fill(db, sheet, ws, cols, category_id)
    how.column_dimensions["A"].width, how.column_dimensions["B"].width, how.column_dimensions["C"].width, how.column_dimensions["D"].width = 22, 24, 62, 52
    how["A1"] = "How to fill in the Products sheet"
    how["A1"].font = st["title"]
    for line in ("One row is one product. Dark blue columns are needed for a new product. Brown columns are facts that Indian law asks for, on the product page or on the invoice.",
                 "An empty cell changes nothing. To empty a field that has a value, type the word clear.",
                 "To add products, fill in new rows. To change products, first download the file with your products, change only what you want, and import it.",
                 "A new row with a name but without price and stock is left out, so the list can also hold parts that you may sell later. A sample product becomes yours when you give it your own price or stock.",
                 "In the admin, open Products, then Import from Excel. You see every change before anything is saved. New products stay hidden until you make them active.",
                 "Photos are not in this file. Name them after the SKU, for example BB-SEN-001-1.jpg and BB-SEN-001-2.jpg, and drop them all on the page Pictures."):
        how.append([line])
    how.append([])
    how.append(["Column", "Needed", "What to write", "Example"])
    for c in how[how.max_row]:
        c.font, c.fill = st["head"], st["needed"]
    for c in cols:
        how.append([c.label, "Yes, for a new product" if c.needed else "For the GST invoice" if c.key == "hsn_code" else "By law, before you sell it" if c.key in LAW else "", c.help, example if c.key == "category" else EXAMPLE.get(c.key, "")])
        for cell in how[how.max_row]:
            cell.alignment = st["wrap"]
        how.cell(how.max_row, 1).font = st["bold"]
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def _fill(db: Session, sheet: Sheet, ws: Any, cols: list[Column], category_id: int | None) -> None:
    where = [Product.status != "archived"]
    if category_id:
        where.append(Product.category_id.in_(catalog.descendants(catalog.category_tree(db), category_id)))
    if (db.scalar(select(func.count(ProductVariant.id)).join(Product).where(*where)) or 0) > MAX_ROWS:
        raise ApiError(422, "too_many", f"One file can hold {MAX_ROWS:,} rows. Choose a category to get fewer products.")
    items = db.scalars(select(Product).where(*where).order_by(Product.id).options(selectinload(Product.variants), selectinload(Product.specs), selectinload(Product.tags))).unique().all()
    level = {x.variant_id: x.on_hand for x in db.scalars(select(InventoryLevel).where(InventoryLevel.warehouse_id == sheet.house.id))} if sheet.house else {}
    names = {id(c): k for k, c in sheet.paths.items()}

    def label(d: SpecDefinition) -> str:
        return d.label if sheet.definitions.get(d.label.lower()) is d else d.key

    def safely(parts: list[str]) -> str:
        text = "; ".join(parts)
        return text if _pieces(text) == parts else ""  # what the file cannot say stays out, and an empty cell changes nothing

    for p in items:
        for n, v in enumerate(p.variants):
            row: list[Any] = []
            for c in cols:
                value: Any
                if c.key == "sku":
                    value = v.sku
                elif c.on == "variant":
                    value = None if p.kind == "kit" and c.key == "price" else getattr(v, c.key)
                elif c.key == "stock":
                    value = None if p.kind == "kit" else level.get(v.id, 0)
                elif n:
                    value = None  # facts of the product stand on its first row only
                elif c.key == "category":
                    value = names.get(id(p.category), p.category.slug)
                elif c.key == "gst_rate":
                    value = p.tax_class.rate
                elif c.key == "brand":
                    value = p.brand.name if p.brand else ""
                elif c.key == "specifications":
                    value = safely([f"{label(s.definition)}: {s.value}" for s in p.specs])
                elif c.key == "package_contents":
                    value = safely([str(x) for x in p.package_contents or []])
                elif c.key == "tags":
                    value = safely([t.name for t in p.tags])
                else:
                    value = getattr(p, c.key)
                if isinstance(value, str) and len(value) > MAX_CELL:
                    value = None
                row.append(float(value) if isinstance(value, Decimal) else safe_cell(value) or None if isinstance(value, str) else value)
            ws.append(row)
