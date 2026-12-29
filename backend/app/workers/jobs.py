"""Background jobs. Each one is safe to run twice and safe to run from two workers at once."""
import base64
import hashlib
import hmac
import json
import logging
import smtplib
import ssl
from datetime import timedelta
from email.message import EmailMessage

import httpx
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from .. import uploads_backup
from ..config import config
from ..db import SessionLocal
from ..models import (
    AIConversation,
    AuthToken,
    Cart,
    InventoryLevel,
    Invoice,
    NewsletterSubscriber,
    Notification,
    Product,
    ProductVariant,
    SearchLog,
    Shipment,
    StockAlert,
    User,
    UserSession,
    utcnow,
)
from ..services import catalog, invoicing, notify, orders, payments, shipping, store_settings
from ..services.invoicing import IST

log = logging.getLogger("shop.worker")


# --- delivery ------------------------------------------------------------------------------------------------------
def deliver(limit: int = 40) -> int:
    sent = 0
    for _ in range(limit):
        with SessionLocal() as db:
            n = db.scalar(select(Notification).where(Notification.status == "queued", Notification.next_attempt_at <= utcnow()).order_by(Notification.next_attempt_at).limit(1).with_for_update(skip_locked=True))
            if not n:
                break
            try:
                done = {"email": _email, "whatsapp": _whatsapp, "n8n": _n8n}[n.channel](db, n)
                n.status = "sent" if done else "not_configured"
                n.sent_at = utcnow() if done else None
                n.attempts += 1
                sent += done
            except Exception as e:  # one bad address must not block the queue
                log.warning("Notification %s failed: %s", n.id, type(e).__name__)
                notify.schedule_retry(n, f"{type(e).__name__}: {e}")
            db.commit()
    return sent


def _email(db: Session, n: Notification) -> bool:
    if not config.email_ready:
        return False
    sender, subject = f"{store_settings.get(db, 'branding')['name']} <{config.mail_from}>", n.subject.replace("\n", " ")
    text, page = n.body + (f"\n\n{n.link}" if n.link else ""), notify.render_email(db, n)
    key = f"n{n.id}.{hashlib.sha256(n.dedupe_key.encode()).hexdigest()[:16]}"
    files = []
    if (oid := n.payload.get("attach_invoice")) and (inv := db.scalar(select(Invoice).where(Invoice.order_id == oid))):
        files.append((f"{inv.number.replace('/', '-')}.pdf", invoicing.invoice_pdf(inv)))
    (_resend if config.resend_api_key else _smtp)(sender, n.recipient, subject, text, page, key, files)
    return True


def _resend(sender: str, to: str, subject: str, text: str, page: str, key: str, files: list[tuple[str, bytes]]) -> None:
    r = httpx.post("https://api.resend.com/emails", timeout=20, headers={"Authorization": f"Bearer {config.resend_api_key}", "Idempotency-Key": key},
                   json={"from": sender, "to": [to], "subject": subject, "text": text, "html": page, "attachments": [{"filename": name, "content": base64.b64encode(data).decode()} for name, data in files]})
    r.raise_for_status()


def _smtp(sender: str, to: str, subject: str, text: str, page: str, key: str, files: list[tuple[str, bytes]]) -> None:
    m = EmailMessage()
    m["Subject"], m["From"], m["To"], m["Message-ID"] = subject, sender, to, f"<{key}@{config.mail_from.split('@')[-1]}>"
    m.set_content(text)
    m.add_alternative(page, subtype="html")
    for name, data in files:
        m.add_attachment(data, maintype="application", subtype="pdf", filename=name)
    ctx = ssl.create_default_context()
    if config.smtp_port == 465:
        with smtplib.SMTP_SSL(config.smtp_host, 465, timeout=20, context=ctx) as s:
            s.login(config.smtp_user or "", config.smtp_password or "")
            s.send_message(m)
        return
    with smtplib.SMTP(config.smtp_host, config.smtp_port, timeout=20) as s:
        if config.smtp_tls:
            s.starttls(context=ctx)
        if config.smtp_user:
            s.login(config.smtp_user, config.smtp_password or "")
        s.send_message(m)


def _whatsapp(db: Session, n: Notification) -> bool:
    if not (config.whatsapp_token and config.whatsapp_phone_number_id):
        return False
    r = httpx.post(f"https://graph.facebook.com/{config.whatsapp_api_version}/{config.whatsapp_phone_number_id}/messages", timeout=15, headers={"Authorization": f"Bearer {config.whatsapp_token}"},
                   json={"messaging_product": "whatsapp", "to": n.recipient.lstrip("+"), "type": "template", "template": {"name": n.payload["template"], "language": {"code": "en"}, "components": [
                       {"type": "body", "parameters": [{"type": "text", "text": str(p)} for p in n.payload.get("params", [])]}]}})
    r.raise_for_status()
    return True


def _n8n(db: Session, n: Notification) -> bool:
    if not config.n8n_webhook_url:
        return False
    raw = json.dumps({**n.payload, "id": n.id, "at": n.created_at.isoformat()}).encode()
    sig = hmac.new((config.n8n_webhook_secret or "").encode(), raw, hashlib.sha256).hexdigest()
    httpx.post(config.n8n_webhook_url, content=raw, timeout=10, headers={"Content-Type": "application/json", "X-Store-Signature": sig}).raise_for_status()
    return True


# --- orders and payments -------------------------------------------------------------------------------------------
def expire_orders() -> int:
    done = 0
    with SessionLocal() as db:
        ids = orders.stale_unpaid(db)
    for oid in ids:
        with SessionLocal() as db:
            try:
                o = orders.lock(db, oid)
                if oid in orders.stale_unpaid(db, 10_000):  # still stale now that we hold the lock
                    orders.expire_unpaid(db, o)
                    done += 1
                db.commit()
            except Exception:
                log.exception("Could not expire order %s", oid)
    return done


def reconcile_payments() -> int:
    with SessionLocal() as db:
        return payments.reconcile(db)


def reconcile_refunds() -> int:
    with SessionLocal() as db:
        return payments.reconcile_refunds(db)


def poll_tracking(limit: int = 60) -> int:
    """Webhooks do the real work. This catches the ones that never arrived."""
    n = 0
    with SessionLocal() as db:
        ids = list(db.scalars(select(Shipment.id).where(Shipment.provider == "shiprocket", Shipment.awb != "", Shipment.status.in_(["created", "shipped", "in_transit", "out_for_delivery", "ndr", "rto"]), Shipment.updated_at < utcnow() - timedelta(hours=3)).order_by(Shipment.updated_at).limit(limit)))
    for sid in ids:
        with SessionLocal() as db:
            try:
                s = db.get(Shipment, sid)
                shipping.refresh(db, s)
                s.updated_at = utcnow()
                db.commit()
                n += 1
            except Exception as e:
                log.warning("Tracking poll for shipment %s failed: %s", sid, e)
    return n


# --- marketing and stock -------------------------------------------------------------------------------------------
def abandoned_carts() -> int:
    """One reminder per cart, only to verified customers who agreed to marketing."""
    with SessionLocal() as db:
        s = store_settings.get(db, "notifications")
        if not s["abandoned_cart_enabled"]:
            return 0
        off = select(NewsletterSubscriber.email).where(NewsletterSubscriber.is_active.is_(False))
        rows = db.execute(select(Cart, User).join(User, User.id == Cart.user_id).where(
            Cart.reminded_at.is_(None), Cart.updated_at < utcnow() - timedelta(hours=float(s["abandoned_cart_hours"])), Cart.updated_at > utcnow() - timedelta(days=7), Cart.items.any(),
            User.is_active, User.email_verified_at.is_not(None), User.preferences["marketing"].astext == "true", User.email.not_in(off)).limit(200)).all()
        for cart, user in rows:
            names = "\n\n".join(f"{i.qty} × {i.variant.label}" for i in cart.items if not i.saved_for_later)
            if names:
                notify.queue(db, key=f"cart:{cart.id}:{cart.updated_at:%Y%m%d%H}", channel="email", template="abandoned_cart", recipient=user.email, user_id=user.id, subject="Your parts are still in the cart", body=f"Hi {user.name}, you left these in your cart:\n\n{names}", link=f"{config.site_url}/cart")
            stamp = cart.updated_at
            cart.reminded_at, cart.updated_at = utcnow(), stamp
        db.commit()
        return len(rows)


def back_in_stock() -> int:
    n = 0
    with SessionLocal() as db:
        alerts = db.scalars(select(StockAlert).where(StockAlert.notified_at.is_(None)).order_by(StockAlert.id).limit(500).with_for_update(skip_locked=True)).all()
        stock = catalog.stock_map(db, [a.variant_id for a in alerts])
        for a in alerts:
            v = a.variant
            if stock.get(a.variant_id, 0) >= v.min_qty and v.is_active and v.product.status == "active":
                notify.queue(db, key=f"stock:{a.id}:{utcnow():%Y%m%d}", channel="email", template="back_in_stock", recipient=a.email, subject=f"{v.label} is back in stock", body=f"You asked us to tell you when {v.label} was available. Stock is limited and is not held for you.", link=f"{config.site_url}/products/{v.product.slug}")
                a.notified_at = utcnow()
                n += 1
        db.commit()
    return n


def low_stock_digest() -> int:
    with SessionLocal() as db:
        to = store_settings.get(db, "notifications")["low_stock_email"]
        if not to:
            return 0
        free = func.coalesce(func.sum(InventoryLevel.on_hand - InventoryLevel.reserved), 0)
        rows = db.execute(select(ProductVariant, free).join(Product).outerjoin(InventoryLevel, InventoryLevel.variant_id == ProductVariant.id).where(Product.kind == "simple", Product.status == "active", ProductVariant.is_active)
                          .group_by(ProductVariant.id, Product.id).having(free <= ProductVariant.low_stock_threshold).order_by(free).limit(100)).all()
        if rows:
            day = utcnow().astimezone(IST).date()
            notify.queue(db, key=f"low-stock:{day}", channel="email", template="low_stock", recipient=to, subject=f"{len(rows)} products are running low", body="\n\n".join(f"{v.label} ({v.sku}): {n} left" for v, n in rows), link=f"{config.site_url}/admin/inventory")
            db.commit()
        return len(rows)


def cleanup() -> int:
    now = utcnow()
    with SessionLocal() as db:
        n = 0
        for stmt in (delete(UserSession).where(UserSession.expires_at < now), delete(AuthToken).where(AuthToken.expires_at < now - timedelta(days=7)), delete(Cart).where(Cart.expires_at < now), delete(SearchLog).where(SearchLog.created_at < now - timedelta(days=180)),
                     delete(AIConversation).where(AIConversation.user_id.is_(None), AIConversation.updated_at < now - timedelta(days=30)), delete(Notification).where(Notification.created_at < now - timedelta(days=365))):
            n += db.execute(stmt).rowcount
        db.commit()
        return n


JOBS = {  # name: (function, seconds between runs)
    "uploads_backup": (uploads_backup.save, 21600),
    "deliver": (deliver, 10), "expire_orders": (expire_orders, 60), "reconcile_payments": (reconcile_payments, 300), "reconcile_refunds": (reconcile_refunds, 900), "back_in_stock": (back_in_stock, 300),
    "poll_tracking": (poll_tracking, 1800), "abandoned_carts": (abandoned_carts, 3600), "low_stock_digest": (low_stock_digest, 21600), "cleanup": (cleanup, 86400),
}
