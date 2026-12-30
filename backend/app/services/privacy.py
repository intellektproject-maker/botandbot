"""Consent records, a copy of someone's data, deletion on request, and how long each kind of data is kept (DPDP Act 2023 and Rules 2025)."""
import hashlib
from datetime import timedelta
from typing import Any

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.orm import Session
from starlette.requests import Request

from ..config import config
from ..errors import ApiError
from ..models import (
    Address,
    AIConversation,
    AuthToken,
    Cart,
    Consent,
    ContentPage,
    Invoice,
    LoyaltyTransaction,
    NewsletterSubscriber,
    Notification,
    Order,
    Question,
    Quotation,
    ReturnRequest,
    Review,
    SavedProject,
    SecurityEvent,
    StockAlert,
    SupportTicket,
    TicketMessage,
    User,
    UserSession,
    WishlistItem,
    utcnow,
)
from . import notify, store_settings

GONE = "Removed at the customer's request."
ENDED = ("delivered", "cancelled", "returned", "refunded", "payment_failed")
KEPT_TICKETS = ("grievance", "privacy")  # proof that a complaint was answered in time


def subject(email: str) -> str:
    return hashlib.sha256(f"consent:{email.strip().lower()}".encode()).hexdigest()


def consent(db: Session, request: Request | None, source: str, email: str, user_id: int | None = None, **purposes: bool) -> None:
    from ..security.core import client_ip, valid_ip
    page = db.scalar(select(ContentPage.updated_at).where(ContentPage.slug == "privacy-policy"))
    for purpose, granted in purposes.items():
        db.add(Consent(user_id=user_id, subject=subject(email), purpose=purpose, granted=granted, source=source, notice_version=str(page.date()) if page else "",
                       ip=valid_ip(client_ip(request)) if request else None))


def history(db: Session, user: User) -> list[dict[str, Any]]:
    rows = db.scalars(select(Consent).where(or_(Consent.user_id == user.id, Consent.subject == subject(user.email))).order_by(Consent.id.desc()).limit(200))
    return [{"purpose": c.purpose, "granted": c.granted, "at": c.created_at, "source": c.source, "notice_version": c.notice_version} for c in rows]


def export(db: Session, user: User) -> dict[str, Any]:
    """Everything the store holds about one person, in a form that people and programs can read."""
    def rows(model: Any, fields: str, *where: Any) -> list[dict[str, Any]]:
        return [{f: getattr(r, f) for f in fields.split()} for r in db.scalars(select(model).where(*where).order_by(model.id))]
    mine = select(Order.id).where(Order.user_id == user.id)
    tickets = db.scalars(select(SupportTicket).where(or_(SupportTicket.user_id == user.id, func.lower(SupportTicket.email) == user.email.lower())).order_by(SupportTicket.id)).all()
    return {
        "made_at": utcnow(), "about": "A copy of the personal data this store holds about you. Passwords and security codes are not included. Payment card details are never stored.",
        "profile": {f: getattr(user, f) for f in ("name", "email", "phone", "account_type", "company_name", "gstin", "referral_code", "preferences", "created_at", "email_verified_at", "phone_verified_at", "last_active_at")},
        "addresses": rows(Address, "label name phone line1 line2 city state_code pincode created_at", Address.user_id == user.id),
        "orders": [{**{f: getattr(o, f) for f in ("number", "created_at", "status", "payment_status", "payment_method", "customer_name", "email", "phone", "company_name", "gstin", "shipping_address", "billing_address", "grand_total", "customer_note")},
                    "items": [{"name": i.name, "sku": i.sku, "qty": i.qty, "total": i.line_total} for i in o.items]} for o in db.scalars(select(Order).where(Order.user_id == user.id).order_by(Order.id))],
        "invoices": rows(Invoice, "number invoice_date total", Invoice.order_id.in_(mine)), "returns": rows(ReturnRequest, "number kind status reason created_at", ReturnRequest.order_id.in_(mine)),
        "quotations": rows(Quotation, "number status name organisation email phone gstin requirement created_at", Quotation.user_id == user.id),
        "reviews": rows(Review, "rating title body created_at", Review.user_id == user.id), "questions": rows(Question, "question answer created_at", Question.user_id == user.id),
        "support": [{"number": t.number, "subject": t.subject, "status": t.status, "created_at": t.created_at, "messages": [{"from_store": m.from_staff, "text": m.body, "at": m.created_at} for m in t.messages if not m.internal]} for t in tickets],
        "saved_projects": rows(SavedProject, "name inputs items created_at", SavedProject.user_id == user.id),
        "assistant_chats": [{"title": c.title, "at": c.created_at, "messages": [{"role": m.role, "text": m.content} for m in c.messages]} for c in db.scalars(select(AIConversation).where(AIConversation.user_id == user.id))],
        "points": rows(LoyaltyTransaction, "points reason created_at", LoyaltyTransaction.user_id == user.id),
        "messages_we_sent": rows(Notification, "channel template subject status created_at", Notification.user_id == user.id),
        "signed_in_devices": rows(UserSession, "user_agent ip created_at expires_at", UserSession.user_id == user.id), "consents": history(db, user)}


def can_erase(db: Session, user: User) -> None:
    if user.is_staff:
        raise ApiError(409, "staff", "Staff accounts cannot be deleted here. The owner can close them in the admin.")
    if db.scalar(select(Order.id).where(Order.user_id == user.id, Order.status.not_in(ENDED)).limit(1)):
        raise ApiError(409, "open_orders", "You have an order that is not finished. You can delete the account after it is delivered or cancelled.")


def erase(db: Session, user: User, request: Request | None = None, why: str = "erasure") -> None:
    """Orders and invoices stay for the time the law requires. Everything else goes now."""
    can_erase(db, user)
    old, uid = user.email, user.id
    for model in (Address, AuthToken, UserSession, WishlistItem, SavedProject, AIConversation, Cart, Notification, LoyaltyTransaction):
        db.execute(delete(model).where(model.user_id == uid))
    db.execute(delete(StockAlert).where(func.lower(StockAlert.email) == old.lower()))
    db.execute(delete(NewsletterSubscriber).where(NewsletterSubscriber.email == old.lower()))
    mine = or_(SupportTicket.user_id == uid, func.lower(SupportTicket.email) == old.lower())
    gone = select(SupportTicket.id).where(mine, SupportTicket.category.not_in(KEPT_TICKETS))
    db.execute(update(TicketMessage).where(TicketMessage.ticket_id.in_(gone)).values(body=GONE).execution_options(synchronize_session=False))
    db.execute(update(SupportTicket).where(SupportTicket.id.in_(gone)).values(name="Former customer", email="", subject="Removed", status="resolved").execution_options(synchronize_session=False))
    for q in db.scalars(select(Quotation).where(Quotation.user_id == uid, Quotation.order_id.is_(None))):
        _clear_quotation(q)
    consent(db, request, why, old, uid, account=False, marketing=False)
    user.email, user.name, user.phone = f"erased-{uid}@erased.invalid", "Former customer", None
    user.password_hash = user.google_sub = user.totp_secret = user.company_name = user.gstin = None
    user.totp_enabled, user.recovery_codes, user.preferences, user.is_active, user.erased_at = False, [], {}, False, utcnow()
    user.email_verified_at = user.phone_verified_at = user.erase_after = None
    notify.queue(db, key=f"erased:{uid}", channel="email", template="account_erased", recipient=old, subject="Your account was deleted",
                 body="We deleted your account, addresses, saved projects, chats and preferences. We keep past orders and invoices for as long as tax and company law require, and use them for nothing else.")


def _clear_quotation(q: Quotation) -> None:
    from ..integrations import storage
    if q.po_file:
        storage.delete_private(q.po_file)
    q.name, q.email, q.phone, q.organisation, q.gstin, q.requirement, q.po_file = "Removed", "", "", "", "", "", None


def tidy(db: Session) -> int:
    """Runs once a day. Deletes what is no longer needed, so that a leak could never expose old data."""
    s, now, n = store_settings.get(db, "privacy"), utcnow(), 0

    def ago(years: float) -> Any:
        return now - timedelta(days=365.25 * years)
    for stmt in (delete(AIConversation).where(AIConversation.updated_at < ago(1)), delete(SupportTicket).where(SupportTicket.status == "resolved", SupportTicket.updated_at < ago(max(1, s["ticket_years"]))),
                 delete(StockAlert).where(or_(StockAlert.notified_at < now - timedelta(days=90), StockAlert.created_at < ago(1))), delete(SecurityEvent).where(SecurityEvent.created_at < now - timedelta(days=400)),
                 delete(NewsletterSubscriber).where(NewsletterSubscriber.is_active.is_(False), NewsletterSubscriber.updated_at < ago(1))):
        n += db.execute(stmt.execution_options(synchronize_session=False)).rowcount
    for q in db.scalars(select(Quotation).where(Quotation.order_id.is_(None), Quotation.email != "", Quotation.created_at < ago(max(1, s["ticket_years"]))).limit(200)):
        _clear_quotation(q)
        n += 1
    for o in db.scalars(select(Order).where(Order.email != "", Order.created_at < ago(max(8, s["order_years"]))).limit(200)):
        blank = {"name": "Removed", "phone": "", "line1": "", "line2": ""}
        o.email, o.phone, o.customer_name, o.customer_note = "", "", "Removed", ""
        o.shipping_address, o.billing_address = {**o.shipping_address, **blank}, {**o.billing_address, **blank}
        if inv := db.scalar(select(Invoice).where(Invoice.order_id == o.id)):
            c = inv.snapshot["customer"]
            inv.snapshot = {**inv.snapshot, "customer": {**c, "name": "Removed", "email": "", "phone": "", "billing": {**c["billing"], **blank}, "shipping": {**c["shipping"], **blank}}}
        n += 1
    unused = ago(max(1, s["inactive_years"]))
    for u in db.scalars(select(User).where(User.is_staff.is_(False), User.erased_at.is_(None), func.coalesce(User.last_active_at, User.created_at) < unused).limit(200)):
        if db.scalar(select(Order.id).where(Order.user_id == u.id, or_(Order.created_at > unused, Order.status.not_in(ENDED))).limit(1)):
            continue
        if not u.erase_after:
            u.erase_after = now + timedelta(days=30)
            notify.queue(db, key=f"unused:{u.id}:{now:%Y%m}", channel="email", template="account_unused", recipient=u.email, user_id=u.id, subject="We will delete your unused account",
                         body=f"You have not used your account for {int(s['inactive_years'])} years, so we will delete it on {u.erase_after:%d %B %Y}. Sign in before then if you want to keep it.", link=f"{config.site_url}/login")
        elif u.erase_after < now:
            erase(db, u, why="unused")
        n += 1
    db.commit()
    return n


