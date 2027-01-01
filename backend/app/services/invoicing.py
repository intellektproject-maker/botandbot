"""GST invoices, credit notes and quotation PDFs. Figures are frozen when the document is issued."""
import io
from decimal import Decimal
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape
from zoneinfo import ZoneInfo

from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..india import STATES, financial_year, inr, pct, rupees
from ..models import CreditNote, Invoice, Order, OrderItem, Refund, ReturnItem, utcnow
from . import store_settings
from .numbers import next_number
from .pricing import included_tax, split_tax

IST = ZoneInfo("Asia/Kolkata")
_FONTS = Path(__file__).parent.parent / "assets" / "fonts"
pdfmetrics.registerFont(TTFont("Doc", str(_FONTS / "DejaVuSans.ttf")))
pdfmetrics.registerFont(TTFont("Doc-Bold", str(_FONTS / "DejaVuSans-Bold.ttf")))
pdfmetrics.registerFontFamily("Doc", normal="Doc", bold="Doc-Bold")


def _lines(items: list[OrderItem], seller_state: str, place: str) -> list[dict[str, Any]]:
    out = []
    for i in items:
        split = split_tax(i.tax_amount, seller_state, place)
        out.append({"name": i.name, "sku": i.sku, "hsn": i.hsn_code, "qty": i.qty, "discount": str(i.discount),
                    "unit_price": str(rupees(i.unit_price)), "rate": str(i.gst_rate), "taxable": str(i.taxable_value),
                    **{k: str(v) for k, v in split.items()}, "total": str(i.line_total)})
    return out


def _totals(lines: list[dict]) -> dict[str, Decimal]:
    return {k: sum((Decimal(ln[k]) for ln in lines), Decimal(0)) for k in ("taxable", "cgst", "sgst", "igst", "total")}


def _party(order: Order) -> dict[str, Any]:
    return {"name": order.customer_name, "company": order.company_name, "gstin": order.gstin, "email": order.email,
            "phone": order.phone, "billing": order.billing_address, "shipping": order.shipping_address}


def issue_invoice(db: Session, order: Order) -> Invoice:
    """One invoice per order. Without a seller GSTIN this is a bill of supply-style receipt marked as not a tax invoice."""
    existing = db.scalar(select(Invoice).where(Invoice.order_id == order.id))
    if existing:
        return existing
    seller, brand = store_settings.get(db, "seller"), store_settings.get(db, "branding")
    today = utcnow().astimezone(IST).date()
    fy = financial_year(today)
    place, home = order.shipping_address["state_code"], seller["state_code"]
    lines = _lines(order.items, home, place)
    extras = order.shipping_total + order.cod_fee
    if extras:
        rate = Decimal(order.tax_breakup["shipping"]["rate"])
        taxable, tax = included_tax(extras, rate)
        lines.append({"name": "Shipping and handling", "sku": "", "hsn": "", "qty": 1, "discount": "0.00",
                      "unit_price": str(extras), "rate": str(rate), "taxable": str(taxable),
                      **{k: str(v) for k, v in split_tax(tax, home, place).items()}, "total": str(extras)})
    t = _totals(lines)
    number = f"{seller['invoice_prefix'][:4]}{fy}/{next_number(db, f'invoice:{fy}'):05d}"
    inv = Invoice(number=number, order_id=order.id, invoice_date=today, taxable_value=t["taxable"], cgst=t["cgst"],
                  sgst=t["sgst"], igst=t["igst"], total=t["total"], snapshot={
        "is_tax_invoice": bool(seller["gstin"]), "brand": brand["name"], "seller": dict(seller), "customer": _party(order),
        "lines": lines, "order_number": order.number, "order_date": order.created_at.astimezone(IST).date().isoformat(),
        "place_of_supply": f"{STATES.get(place, '')} ({place})",
        "sgst_label": order.tax_breakup.get("sgst_label", "SGST"), "payment_method": order.payment_method,
        "coupon": order.coupon_code, "discount": str(order.coupon_discount + order.points_discount)})
    db.add(inv)
    db.flush()
    return inv


def issue_credit_note(db: Session, order: Order, refund: Refund) -> CreditNote | None:
    inv = db.scalar(select(Invoice).where(Invoice.order_id == order.id))
    if not inv or db.scalar(select(CreditNote.id).where(CreditNote.refund_id == refund.id)):
        return None
    share = refund.amount / inv.total if inv.total else Decimal(0)
    seller = store_settings.get(db, "seller")
    home, place = inv.snapshot["seller"]["state_code"], order.shipping_address["state_code"]
    returned = db.scalars(select(ReturnItem).where(ReturnItem.return_id == refund.return_id)).all() if refund.return_id else []
    lines = []
    by_item = [(r.order_item, r.qty) for r in returned]
    exact = sum((rupees(i.line_total * q / i.qty) for i, q in by_item), Decimal(0))
    if by_item and exact == refund.amount:
        for i, q in by_item:
            total = rupees(i.line_total * q / i.qty)
            taxable, tax = included_tax(total, i.gst_rate)
            lines.append({"name": i.name, "sku": i.sku, "hsn": i.hsn_code, "qty": q, "discount": str(rupees(i.discount * q / i.qty)),
                          "unit_price": str(rupees(i.unit_price)), "rate": str(i.gst_rate), "taxable": str(taxable),
                          **{k: str(v) for k, v in split_tax(tax, home, place).items()}, "total": str(total)})
    else:  # part refund: reduce each GST rate on the invoice in proportion
        rates: dict[str, Decimal] = {}
        for ln in inv.snapshot["lines"]:
            rates[ln["rate"]] = rates.get(ln["rate"], Decimal(0)) + Decimal(ln["total"])
        left = refund.amount
        for n, (rate, total) in enumerate(rates.items()):
            amount = left if n == len(rates) - 1 else min(rupees(total * share), left)
            left -= amount
            taxable, tax = included_tax(amount, Decimal(rate))
            lines.append({"name": f"Value adjustment at {pct(rate)}% GST", "sku": "", "hsn": "", "qty": 1, "discount": "0.00",
                          "unit_price": str(amount), "rate": rate, "taxable": str(taxable),
                          **{k: str(v) for k, v in split_tax(tax, home, place).items()}, "total": str(amount)})
    t = _totals(lines)
    today = utcnow().astimezone(IST).date()
    fy = financial_year(today)
    note = CreditNote(number=f"{seller['credit_prefix'][:4]}{fy}/{next_number(db, f'credit:{fy}'):05d}", invoice_id=inv.id,
                      refund_id=refund.id, note_date=today, taxable_value=t["taxable"], cgst=t["cgst"], sgst=t["sgst"],
                      igst=t["igst"], total=t["total"],
                      snapshot={**inv.snapshot, "lines": lines, "invoice_number": inv.number,
                                "invoice_date": inv.invoice_date.isoformat(), "reason": refund.reason})
    db.add(note)
    db.flush()
    return note


# --- PDF -----------------------------------------------------------------------------------------------------------
INK, MUTED, LINE = colors.HexColor("#0b1424"), colors.HexColor("#5a6473"), colors.HexColor("#dfe3e9")
BODY = ParagraphStyle("body", fontName="Doc", fontSize=8, leading=11, textColor=INK)
SMALL = ParagraphStyle("small", parent=BODY, fontSize=7, leading=9.5, textColor=MUTED)
RIGHT = ParagraphStyle("right", parent=BODY, alignment=TA_RIGHT)
TITLE = ParagraphStyle("title", parent=BODY, fontName="Doc-Bold", fontSize=15, leading=19)
HEAD = ParagraphStyle("head", parent=BODY, fontName="Doc-Bold")
HEAD_RIGHT = ParagraphStyle("head-right", parent=HEAD, alignment=TA_RIGHT)


def _p(text: object, style: ParagraphStyle = BODY) -> Paragraph:
    return Paragraph(escape(str(text)).replace("\n", "<br/>"), style)


def _addr(a: dict[str, Any]) -> str:
    state = STATES.get(a.get("state_code", ""), "")
    return "\n".join(x for x in [a.get("name"), a.get("line1"), a.get("line2"), f"{a.get('city')}, {state} {a.get('pincode')}",
                                 a.get("phone")] if x)


def _build(story: list, footer: str, title: str) -> bytes:
    buf = io.BytesIO()

    def page(canvas, doc):
        canvas.setFont("Doc", 7)
        canvas.setFillColor(MUTED)
        canvas.drawString(15 * mm, 9 * mm, footer[:150])
        canvas.drawRightString(195 * mm, 9 * mm, f"Page {doc.page}")
    SimpleDocTemplate(buf, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=14 * mm, bottomMargin=18 * mm,
                      title=title).build(story, onFirstPage=page, onLaterPages=page)
    return buf.getvalue()


def _table(rows: list, widths: list[float], numeric_from: int) -> Table:
    t = Table(rows, colWidths=[w * mm for w in widths], repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef2fb")), ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"), ("ALIGN", (numeric_from, 0), (-1, -1), "RIGHT"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
    return t


def _seller_block(s: dict[str, Any]) -> str:
    return "\n".join(x for x in [s["legal_name"], s["address"], f"GSTIN: {s['gstin']}" if s.get("gstin") else "",
                                 f"CIN: {s['cin']}" if s.get("cin") else ""] if x)


def _tax_pdf(doc: Invoice | CreditNote, credit: bool) -> bytes:
    s = doc.snapshot
    cust = s["customer"]
    if credit:
        heading = "Credit note"
        meta = [("Credit note no.", doc.number), ("Date", f"{doc.note_date:%d %b %Y}"), ("Against invoice", s["invoice_number"]),
                ("Reason", s.get("reason") or "Refund")]
    else:
        heading = "Tax invoice" if s["is_tax_invoice"] else "Order receipt (not a tax invoice)"
        meta = [("Invoice no.", doc.number), ("Invoice date", f"{doc.invoice_date:%d %b %Y}")]
    meta += [("Order no.", s["order_number"]), ("Place of supply", s["place_of_supply"])]
    if s["is_tax_invoice"] and not credit:
        meta.append(("Reverse charge", "No"))  # rule 46(p) of the CGST Rules. The store only sells, so the seller always pays the tax
    story: list = [
        Table([[_p(s["brand"], TITLE), _p(heading, ParagraphStyle("t", parent=TITLE, alignment=TA_RIGHT, fontSize=12))]],
              colWidths=[80 * mm, 100 * mm]), Spacer(1, 4 * mm),
        Table([[_p(_seller_block(s["seller"])), Table([[_p(k, SMALL), _p(v)] for k, v in meta], colWidths=[30 * mm, 55 * mm],
                                                      style=[("TOPPADDING", (0, 0), (-1, -1), 1), ("BOTTOMPADDING", (0, 0), (-1, -1), 1)])]],
              colWidths=[92 * mm, 88 * mm], style=[("VALIGN", (0, 0), (-1, -1), "TOP")]), Spacer(1, 4 * mm)]
    bill = _addr(cust["billing"])
    if cust["company"]:
        bill = cust["company"] + "\n" + bill
    if cust["gstin"]:
        bill += f"\nGSTIN: {cust['gstin']}"
    story += [Table([[_p("Bill to", HEAD), _p("Ship to", HEAD)], [_p(bill), _p(_addr(cust["shipping"]))]],
                    colWidths=[90 * mm, 90 * mm], style=[("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEABOVE", (0, 0), (-1, 0), 0.4, LINE)]),
              Spacer(1, 5 * mm)]
    inter = doc.igst > 0
    tax_heads = ["IGST"] if inter else ["CGST", s["sgst_label"]]
    rows = [[_p(h, HEAD) for h in ("Item", "HSN")] + [_p(h, HEAD_RIGHT) for h in ("Qty nos", "Rate", "Discount", "Taxable", "GST %", *tax_heads, "Total")]]
    for ln in s["lines"]:
        taxes = [ln["igst"]] if inter else [ln["cgst"], ln["sgst"]]
        rows.append([[_p(ln["name"]), _p(ln["sku"], SMALL)] if ln["sku"] else _p(ln["name"]), _p(ln["hsn"] or "-"), _p(ln["qty"], RIGHT),
                     *[_p(inr(Decimal(ln[k]), ""), RIGHT) for k in ("unit_price", "discount", "taxable")],
                     _p(pct(ln["rate"]), RIGHT), *[_p(inr(Decimal(x), ""), RIGHT) for x in taxes],
                     _p(inr(Decimal(ln["total"]), ""), RIGHT)])
    story.append(_table(rows, [45, 18, 11, 18, 19, 21, 12, 17, 19] if inter
                        else [32, 18, 11, 17, 19, 19, 12, 16, 17, 19], 2))
    summary = [("Taxable value", doc.taxable_value)]
    summary += [("IGST", doc.igst)] if inter else [("CGST", doc.cgst), (s["sgst_label"], doc.sgst)]
    summary.append(("Credit total" if credit else "Grand total", doc.total))
    story += [Spacer(1, 4 * mm), Table([["", _p(k, HEAD if n == len(summary) - 1 else BODY), _p(inr(v), RIGHT)]
                                        for n, (k, v) in enumerate(summary)], colWidths=[105 * mm, 40 * mm, 35 * mm],
                                       style=[("LINEABOVE", (1, -1), (-1, -1), 0.6, INK)]), Spacer(1, 6 * mm)]
    notes = "Item rates and totals include GST. Discounts are already deducted from the taxable value."
    if not credit:
        notes += {"razorpay": " Paid online through Razorpay.", "cod": " Payment: cash on delivery."}.get(s["payment_method"], "")
        if not s["is_tax_invoice"]:
            notes += " The seller's GSTIN is not configured, so this document cannot be used to claim input tax credit."
    story.append(_p(notes, SMALL))
    if s["seller"].get("invoice_footer"):
        story.append(_p(s["seller"]["invoice_footer"], SMALL))
    story.append(_p("This is a computer-generated document.", SMALL))
    return _build(story, f"{s['seller']['legal_name']} · {doc.number}", f"{heading} {doc.number}")


def invoice_pdf(inv: Invoice) -> bytes:
    return _tax_pdf(inv, False)


def credit_note_pdf(note: CreditNote) -> bytes:
    return _tax_pdf(note, True)


def simple_pdf(db: Session, title: str, meta: list[tuple[str, str]], headers: list[str], widths: list[float],
               rows: list[list[str]], numeric_from: int, after: list[str], total: tuple[str, str] | None = None) -> bytes:
    """Quotations, packing slips and bills of materials."""
    s = store_settings.all_settings(db)
    story: list = [Table([[_p(s["branding"]["name"], TITLE), _p(title, ParagraphStyle("t", parent=TITLE, alignment=TA_RIGHT, fontSize=12))]],
                         colWidths=[80 * mm, 100 * mm]), Spacer(1, 3 * mm), _p(_seller_block(s["seller"])), Spacer(1, 4 * mm)]
    if meta:
        story += [Table([[_p(k, SMALL), _p(v)] for k, v in meta], colWidths=[35 * mm, 145 * mm],
                        style=[("TOPPADDING", (0, 0), (-1, -1), 1), ("BOTTOMPADDING", (0, 0), (-1, -1), 1), ("VALIGN", (0, 0), (-1, -1), "TOP")]),
                  Spacer(1, 4 * mm)]
    story.append(_table([[_p(h, HEAD) for h in headers]] + [[_p(c, RIGHT if n >= numeric_from else BODY) for n, c in enumerate(r)] for r in rows],
                        widths, numeric_from))
    if total:
        story += [Spacer(1, 3 * mm), Table([["", _p(total[0], HEAD), _p(total[1], RIGHT)]], colWidths=[95 * mm, 50 * mm, 35 * mm])]
    story += [Spacer(1, 4 * mm)] + [_p(x, SMALL) for x in after if x]
    return _build(story, s["seller"]["legal_name"], title)
