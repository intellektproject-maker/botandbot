"""Background jobs. Each one is safe to run twice and safe to run from two workers at once."""
import base64
import hashlib
import logging
import smtplib
import ssl
from datetime import timedelta
from email.message import EmailMessage
from typing import Any

import httpx
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from .. import logs_archive, uploads_backup
from ..config import config
from ..db import SessionLocal
from ..india import inr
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
    SecurityEvent,
    Shipment,
    StockAlert,
    SupportTicket,
    User,
    UserSession,
    utcnow,
)
from ..security import events, vault
from ..services import catalog, invoicing, notify, orders, payments, privacy, reports, shipping, store_settings
from ..services.invoicing import IST

log = logging.getLogger("shop.worker")


SECRET_LINKS = {"reset_password", "verify_email", "staff_invite", "quote_received", "quote_ready", "phone_code", "newsletter_confirm"}


# --- delivery ------------------------------------------------------------------------------------------------------
def deliver(limit: int = 40) -> int:
    sent = 0
    for _ in range(limit):
        with SessionLocal() as db:
            n = db.scalar(select(Notification).where(Notification.status == "queued", Notification.next_attempt_at <= utcnow()).order_by(Notification.next_attempt_at).limit(1).with_for_update(skip_locked=True))
            if not n:
                break
            try:
                done = {"email": _email, "whatsapp": _whatsapp}[n.channel](db, n)
                n.status = "sent" if done else "not_configured"
                n.sent_at = utcnow() if done else None
                n.attempts += 1
                sent += done
                if done and n.template in SECRET_LINKS:
                    n.link = ""  # nobody who reads the message log later can use it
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
    answers = store_settings.get(db, "contact")["email"]  # the sender address has no inbox, so an answer goes to the address in the settings
    key = f"n{n.id}.{hashlib.sha256(n.dedupe_key.encode()).hexdigest()[:16]}"
    files = []
    if (oid := n.payload.get("attach_invoice")) and (inv := db.scalar(select(Invoice).where(Invoice.order_id == oid))):
        files.append((f"{inv.number.replace('/', '-')}.pdf", invoicing.invoice_pdf(inv)))
    (_resend if config.resend_api_key else _smtp)(sender, answers, n.recipient, subject, text, page, key, files)
    return True


def _resend(sender: str, answers: str, to: str, subject: str, text: str, page: str, key: str, files: list[tuple[str, bytes]]) -> None:
    r = httpx.post("https://api.resend.com/emails", timeout=20, headers={"Authorization": f"Bearer {config.resend_api_key}", "Idempotency-Key": key},
                   json={"from": sender, **({"reply_to": answers} if answers else {}), "to": [to], "subject": subject, "text": text, "html": page, "attachments": [{"filename": name, "content": base64.b64encode(data).decode()} for name, data in files]})
    r.raise_for_status()


def _smtp(sender: str, answers: str, to: str, subject: str, text: str, page: str, key: str, files: list[tuple[str, bytes]]) -> None:
    m = EmailMessage()
    m["Subject"], m["From"], m["To"], m["Message-ID"] = subject, sender, to, f"<{key}@{config.mail_from.split('@')[-1]}>"
    if answers:
        m["Reply-To"] = answers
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
    if n.payload.get("one_time_code"):  # an "authentication" template: the code goes in the text and in the copy button
        text = [{"type": "text", "text": n.link}]
        parts: list[dict[str, Any]] = [{"type": "body", "parameters": text}, {"type": "button", "sub_type": "url", "index": "0", "parameters": text}]
        r = httpx.post(f"https://graph.facebook.com/{config.whatsapp_api_version}/{config.whatsapp_phone_number_id}/messages", timeout=15, headers={"Authorization": f"Bearer {config.whatsapp_token}"},
                       json={"messaging_product": "whatsapp", "recipient_type": "individual", "to": n.recipient.lstrip("+"), "type": "template",
                             "template": {"name": n.payload["template"], "language": {"code": "en"}, "components": parts}})
        r.raise_for_status()
        return True
    r = httpx.post(f"https://graph.facebook.com/{config.whatsapp_api_version}/{config.whatsapp_phone_number_id}/messages", timeout=15, headers={"Authorization": f"Bearer {config.whatsapp_token}"},
                   json={"messaging_product": "whatsapp", "to": n.recipient.lstrip("+"), "type": "template", "template": {"name": n.payload["template"], "language": {"code": "en"}, "components": [
                       {"type": "body", "parameters": [{"type": "text", "text": str(p)} for p in n.payload.get("params", [])]}]}})
    r.raise_for_status()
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
        s = store_settings.all_settings(db)
        to = s["notifications"]["low_stock_email"] or (notify.staff_address(s) if s["notifications"]["staff_alerts"] else "")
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


# --- for the shop owner --------------------------------------------------------------------------------------------
def daily_summary() -> int:
    """Yesterday in one email, after 8 AM in India."""
    now = utcnow().astimezone(IST)
    day = now.date() - timedelta(days=1)
    with SessionLocal() as db:
        s = store_settings.all_settings(db)
        if now.hour < 8 or not s["notifications"]["daily_summary"] or db.scalar(select(Notification.id).where(Notification.dedupe_key == f"email:daily:{day}")):
            return 0
        d, week = reports.dashboard(db, day, day), reports.dashboard(db, day - timedelta(days=7), day - timedelta(days=1))
        waiting = db.scalar(select(func.count()).select_from(SupportTicket).where(SupportTicket.status == "open"))
        lines = [f"Orders: {d['orders']}, worth {inr(d['sales'])}. The seven days before had {week['orders']} orders, worth {inr(week['sales'])}.",
                 f"Money received: {inr(d['received'])}. Refunds: {inr(d['refunds'])}. New customers: {d['new_customers']}.",
                 f"Waiting for you now: {d['to_pack']} orders to pack, {waiting} open messages, {len(d['attention'])} orders that need attention.",
                 f"Stock: {d['low_stock_count']} products are low and {d['out_of_stock_count']} are out of stock."]
        if d["best_sellers"]:
            lines.append("Best sellers: " + ", ".join(f"{b['name']} ({b['qty']})" for b in d["best_sellers"][:5]) + ".")
        notify.queue(db, key=f"daily:{day}", channel="email", template="daily_summary", recipient=notify.staff_address(s), subject=f"Your store on {day:%d %B}", body="\n\n".join(lines), link=f"{config.site_url}/admin")
        db.commit()
        return 1


def deadlines() -> int:
    """Complaints must be answered in 48 hours and solved in a month (E-Commerce Rules 2020). Warn before, and again once late."""
    now, n = utcnow(), 0
    with SessionLocal() as db:
        for t in db.scalars(select(SupportTicket).where(SupportTicket.status != "resolved", SupportTicket.answer_by.is_not(None))):
            for name, due, done, early in (("reply", t.answer_by, t.answered_at, timedelta(hours=16)), ("solution", t.solve_by, None, timedelta(days=5))):
                if done or not due or due - early > now:
                    continue
                late = due < now
                notify.staff(db, f"due:{t.id}:{name}:{late}", f"{t.number} {'is late' if late else 'is due soon'}: {t.subject}", f"This {t.category} ticket needs a {name} by {due.astimezone(IST):%d %B, %I:%M %p}.", "/admin/tickets")
                n += 1
        db.commit()
    return n


WATCH = {  # kind: (how many in 15 minutes, what it can mean)
    "sign_in_failed": (30, "Someone may be guessing passwords."), "code_failed": (5, "Someone who knows a password may be guessing the two-step code."), "rate_limited": (200, "One visitor or a robot is sending far too many requests."),
    "bad_signature": (3, "Someone sent payment messages that did not come from Razorpay, or the webhook secret is wrong."), "bad_origin": (20, "Another website may be trying to act as your customers."), "forbidden": (20, "A staff account is trying things that its role does not allow.")}
ALWAYS = {"staff_added": "A staff account was added.", "staff_changed": "The access of a staff account changed.", "role_changed": "A staff role changed.", "two_step_off": "A staff member turned off two-step sign-in.",
          "everyone_signed_out": "Every account was signed out.", "amount_mismatch": "A payment did not match its order.", "payment_mismatch": "A payment was sent for the wrong order."}


def security_watch() -> int:
    """Emails the owner when the security log shows an attack or a change of access."""
    since, n = utcnow() - timedelta(minutes=15), 0
    with SessionLocal() as db:
        counts = dict(db.execute(select(SecurityEvent.kind, func.count()).where(SecurityEvent.created_at > since).group_by(SecurityEvent.kind)).all())
        for kind, (limit, meaning) in WATCH.items():
            if counts.get(kind, 0) >= limit:
                notify.staff(db, f"watch:{kind}:{utcnow():%Y%m%d%H}", "Security alert: " + kind.replace("_", " "), f"{counts[kind]} times in 15 minutes. {meaning}\n\nOpen the security log. If it looks real, follow the incident plan in docs/incident-response.md.", "/admin/security")
                n += 1
        for e in db.scalars(select(SecurityEvent).where(SecurityEvent.created_at > since, SecurityEvent.kind.in_(ALWAYS))):
            notify.staff(db, f"event:{e.id}", "Security notice: " + e.kind.replace("_", " "), f"{ALWAYS[e.kind]} {e.detail}\n\nDone by {e.user.email if e.user else 'an unknown visitor'} from {e.ip or 'an unknown address'}.\n\nIf you did not expect this, sign everyone out from the security page.", "/admin/security")
            n += 1
        db.commit()
    return n


def backup_watch() -> int:
    """A backup that stops, or that cannot be put back, must not go unnoticed. Warns once a day, by email and in the security log."""
    last, test, old = uploads_backup.last_database_backup(), uploads_backup.last_restore_test(), utcnow() - timedelta(hours=30)
    if not last:
        return 0
    with SessionLocal() as db:
        new = test and not db.scalar(select(SecurityEvent.id).where(SecurityEvent.kind == "backup_tested", SecurityEvent.detail == test[1]).limit(1))
    if test and new:
        events.record("backup_tested", detail=test[1])
    if last > old and (not test or test[0] > old):
        return 0
    title, text = "The nightly backup did not run", f"The newest backup of the store is from {last.astimezone(IST):%d %B, %I:%M %p}."
    if last > old and test:
        title, text = "The nightly backup could not be tested", f"The newest backup was not put back into an empty database as a test. The last good test was on {test[0].astimezone(IST):%d %B, %I:%M %p}."
    with SessionLocal() as db:
        if db.scalar(select(SecurityEvent.id).where(SecurityEvent.kind == "backup_missing", SecurityEvent.created_at > utcnow() - timedelta(hours=23)).limit(1)):
            return 0
        notify.staff(db, f"backup:{utcnow():%Y%m%d}", title, f"{text} Open store-backup in Railway, read its log and choose Run now.", "/admin/security")
        db.commit()
    events.record("backup_missing", events.HIGH, detail=f"{title}. {text}")
    return 1


def privacy_tidy() -> int:
    with SessionLocal() as db:
        return privacy.tidy(db) + vault.reseal_files(only_plain=True)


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
    "daily_summary": (daily_summary, 1800), "deadlines": (deadlines, 3600), "security_watch": (security_watch, 300), "backup_watch": (backup_watch, 7200), "privacy_tidy": (privacy_tidy, 86400), "archive_logs": (logs_archive.archive, 21600),
}
