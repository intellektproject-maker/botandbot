"""Outbox. Callers queue inside their own transaction, and the worker delivers with retries."""
import html
from datetime import timedelta
from typing import Any
from urllib.parse import urljoin

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from ..config import config
from ..models import Notification, Order, utcnow
from . import store_settings

RETRY_MINUTES = (1, 5, 30, 120, 720)


def queue(db: Session, *, key: str, channel: str, template: str, recipient: str, subject: str = "", body: str = "",
          link: str = "", user_id: int | None = None, payload: dict[str, Any] | None = None) -> None:
    if not recipient:
        return
    now = utcnow()
    db.execute(insert(Notification).values(
        dedupe_key=f"{channel}:{key}"[:160], channel=channel, template=template, recipient=recipient,
        subject=subject[:200], body=body, link=link, user_id=user_id, payload=payload or {}, next_attempt_at=now, attempts=0,
        status="sent" if channel == "web" else "queued", sent_at=now if channel == "web" else None, error="",
    ).on_conflict_do_nothing(index_elements=["dedupe_key"]))


def order_event(db: Session, order: Order, template: str, subject: str, body: str, key: str = "",
                payload: dict[str, Any] | None = None) -> None:
    """Email always; website bell for signed-in customers; WhatsApp only with consent and an approved template."""
    base = f"order:{order.id}:{template}:{key}"
    path = f"/account/orders/{order.number}" if order.user_id else f"/track?order={order.number}"
    link = config.site_url + path
    queue(db, key=base, channel="email", template=template, recipient=order.email, subject=subject, body=body, link=link,
          user_id=order.user_id, payload=payload)
    if order.user_id:
        queue(db, key=base, channel="web", template=template, recipient=order.email, subject=subject, body=body,
              link=path, user_id=order.user_id)
        name = store_settings.get(db, "notifications")["whatsapp_templates"].get(template)
        if name and order.user and order.user.preferences.get("whatsapp"):
            queue(db, key=base, channel="whatsapp", template=template, recipient=order.phone, user_id=order.user_id,
                  payload={"template": name, "params": [order.customer_name, order.number]})


def staff(db: Session, key: str, subject: str, body: str, path: str = "/admin") -> None:
    """Tells the shop that something needs a person. Goes to the alert address in Settings, or to the shop's contact email."""
    s = store_settings.all_settings(db)
    if s["notifications"]["staff_alerts"]:
        queue(db, key=f"staff:{key}", channel="email", template="staff_alert", recipient=staff_address(s), subject=subject, body=body, link=config.site_url + path)


def staff_address(settings: dict[str, Any]) -> str:
    return settings["notifications"]["staff_email"] or settings["contact"]["email"]


def attention(db: Session, order: Order, message: str) -> None:
    """Marks an order for a person to look at, and tells staff once for each different reason."""
    import hashlib
    order.attention = message[:300]
    staff(db, f"attention:{order.id}:{hashlib.sha256(message.encode()).hexdigest()[:12]}", f"Order {order.number} needs attention", message, f"/admin/orders/{order.number}")


def render_email(db: Session, n: Notification) -> str:
    s = store_settings.all_settings(db)
    brand, seller = s["branding"], s["seller"]
    e = html.escape
    paragraphs = "".join(f"<p style='margin:0 0 14px'>{e(p)}</p>" for p in n.body.split("\n\n") if p.strip())
    button = (f"<p style='margin:22px 0'><a href='{e(n.link)}' style='background:{e(brand['color_primary'])};color:#fff;"
              f"padding:12px 20px;border-radius:6px;text-decoration:none;font-weight:600'>Open</a></p>" if n.link else "")
    top = s["artwork"]["pictures"].get("mail-header", "")
    banner = f"<img src='{e(urljoin(config.site_url, top))}' alt='' width='512' style='display:block;width:100%;border-radius:6px;margin:0 0 20px'>" if top else ""
    return (f"<div style='font-family:Arial,sans-serif;font-size:15px;line-height:1.55;color:#0b1424;max-width:560px;"
            f"margin:auto;padding:24px'>{banner}<p style='font-size:20px;font-weight:700;margin:0 0 20px'>{e(brand['name'])}</p>"
            f"<h1 style='font-size:20px;margin:0 0 14px'>{e(n.subject)}</h1>{paragraphs}{button}"
            f"<p style='color:#5a6473;font-size:12px;margin-top:28px'>{e(seller['legal_name'])}<br>{e(seller['address'])}</p></div>")


def schedule_retry(n: Notification, error: str) -> None:
    n.attempts += 1
    n.error = error[:300]
    if n.attempts > len(RETRY_MINUTES):
        n.status = "failed"
    else:
        n.next_attempt_at = utcnow() + timedelta(minutes=RETRY_MINUTES[n.attempts - 1])
