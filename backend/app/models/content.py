from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, Text, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..security.vault import Sealed
from .base import Base, Row
from .catalog import Product, ProductVariant
from .users import User


class Review(Row, Base):
    __tablename__ = "reviews"
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    rating: Mapped[int]
    title: Mapped[str] = mapped_column(String(120), default="")
    body: Mapped[str] = mapped_column(Text, default="")
    images: Mapped[list[Any]] = mapped_column(default=list, server_default=text("'[]'::jsonb"))
    verified_purchase: Mapped[bool] = mapped_column(default=False)
    status: Mapped[str] = mapped_column(String(10), default="pending", index=True)  # pending | approved | rejected
    user: Mapped[User] = relationship(lazy="joined")
    product: Mapped[Product] = relationship()
    __table_args__ = (UniqueConstraint("product_id", "user_id"), CheckConstraint("rating BETWEEN 1 AND 5", name="rating"))


class Question(Row, Base):
    __tablename__ = "questions"
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    question: Mapped[str] = mapped_column(String(500))
    answer: Mapped[str] = mapped_column(Text, default="")
    answered_at: Mapped[datetime | None]
    status: Mapped[str] = mapped_column(String(10), default="pending", index=True)
    user: Mapped[User] = relationship(lazy="joined")
    product: Mapped[Product] = relationship()


class SupportTicket(Row, Base):
    __tablename__ = "support_tickets"
    number: Mapped[str] = mapped_column(String(30), unique=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(254))
    subject: Mapped[str] = mapped_column(String(160))
    category: Mapped[str] = mapped_column(String(30), default="general")
    status: Mapped[str] = mapped_column(String(12), default="open", index=True)  # open | waiting | resolved
    order_id: Mapped[int | None] = mapped_column(ForeignKey("orders.id", ondelete="SET NULL"))
    assigned_to_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    answer_by: Mapped[datetime | None]  # complaints: 48 hours, E-Commerce Rules 2020
    solve_by: Mapped[datetime | None]  # complaints: one month. Privacy requests: 30 days
    answered_at: Mapped[datetime | None]
    messages: Mapped[list["TicketMessage"]] = relationship(cascade="all, delete-orphan", order_by="TicketMessage.id")


class TicketMessage(Row, Base):
    __tablename__ = "ticket_messages"
    ticket_id: Mapped[int] = mapped_column(ForeignKey("support_tickets.id", ondelete="CASCADE"), index=True)
    author_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    from_staff: Mapped[bool] = mapped_column(default=False)
    internal: Mapped[bool] = mapped_column(default=False)
    body: Mapped[str] = mapped_column(Text)


class Notification(Row, Base):
    """Outbox and delivery log. dedupe_key makes a repeated event send once."""
    __tablename__ = "notifications"
    dedupe_key: Mapped[str] = mapped_column(String(160), unique=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    channel: Mapped[str] = mapped_column(String(10))  # email | whatsapp | web
    template: Mapped[str] = mapped_column(String(40))
    recipient: Mapped[str] = mapped_column(String(254))
    subject: Mapped[str] = mapped_column(String(200), default="")
    body: Mapped[str] = mapped_column(Text, default="")
    link: Mapped[str] = mapped_column(Sealed, default="")  # can hold a password reset link, so it is encrypted and removed after sending
    payload: Mapped[dict[str, Any]] = mapped_column(default=dict)
    status: Mapped[str] = mapped_column(String(14), default="queued")  # queued | sent | failed | not_configured
    attempts: Mapped[int] = mapped_column(default=0)
    next_attempt_at: Mapped[datetime]
    sent_at: Mapped[datetime | None]
    read_at: Mapped[datetime | None]
    error: Mapped[str] = mapped_column(String(300), default="")
    __table_args__ = (Index("ix_notifications_due", "status", "next_attempt_at"),)


class StockAlert(Row, Base):
    __tablename__ = "stock_alerts"
    variant_id: Mapped[int] = mapped_column(ForeignKey("product_variants.id", ondelete="CASCADE"), index=True)
    email: Mapped[str] = mapped_column(String(254))
    notified_at: Mapped[datetime | None]
    variant: Mapped[ProductVariant] = relationship()
    __table_args__ = (UniqueConstraint("variant_id", "email"),)


class NewsletterSubscriber(Row, Base):
    __tablename__ = "newsletter_subscribers"
    email: Mapped[str] = mapped_column(String(254), unique=True)
    is_active: Mapped[bool] = mapped_column(default=True)


class Setting(Base):
    __tablename__ = "settings"
    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    value: Mapped[dict[str, Any]]


class Banner(Row, Base):
    __tablename__ = "banners"
    placement: Mapped[str] = mapped_column(String(20), default="hero")  # hero | promo | announcement
    title: Mapped[str] = mapped_column(String(160))
    subtitle: Mapped[str] = mapped_column(String(300), default="")
    image_url: Mapped[str | None] = mapped_column(String(500))
    mobile_image_url: Mapped[str | None] = mapped_column(String(500))
    video_url: Mapped[str | None] = mapped_column(String(500))
    theme: Mapped[str] = mapped_column(String(8), default="dark", server_default="dark")
    link_url: Mapped[str] = mapped_column(String(300), default="")
    link_label: Mapped[str] = mapped_column(String(40), default="")
    position: Mapped[int] = mapped_column(default=0)
    starts_at: Mapped[datetime | None]
    ends_at: Mapped[datetime | None]
    is_active: Mapped[bool] = mapped_column(default=True)


class ContentPage(Row, Base):
    __tablename__ = "content_pages"
    slug: Mapped[str] = mapped_column(String(80), unique=True)
    title: Mapped[str] = mapped_column(String(160))
    body: Mapped[str] = mapped_column(Text, default="")
    needs_review: Mapped[bool] = mapped_column(default=False)  # shown to staff until the business approves it
    is_published: Mapped[bool] = mapped_column(default=True)
    seo_description: Mapped[str] = mapped_column(String(300), default="")


class BlogPost(Row, Base):
    __tablename__ = "blog_posts"
    slug: Mapped[str] = mapped_column(String(160), unique=True)
    kind: Mapped[str] = mapped_column(String(12), default="blog")  # blog | tutorial | guide
    title: Mapped[str] = mapped_column(String(200))
    excerpt: Mapped[str] = mapped_column(String(400), default="")
    body: Mapped[str] = mapped_column(Text, default="")
    cover_url: Mapped[str | None] = mapped_column(String(500))
    author: Mapped[str] = mapped_column(String(120), default="")
    is_published: Mapped[bool] = mapped_column(default=False)
    published_at: Mapped[datetime | None]


class Faq(Row, Base):
    __tablename__ = "faqs"
    question: Mapped[str] = mapped_column(String(300))
    answer: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(60), default="General")
    position: Mapped[int] = mapped_column(default=0)
    is_published: Mapped[bool] = mapped_column(default=True)


class ProjectTemplate(Row, Base):
    __tablename__ = "project_templates"
    slug: Mapped[str] = mapped_column(String(120), unique=True)
    title: Mapped[str] = mapped_column(String(160))
    summary: Mapped[str] = mapped_column(String(400), default="")
    overview: Mapped[str] = mapped_column(Text, default="")
    skill_level: Mapped[str] = mapped_column(String(14), default="beginner")
    controller: Mapped[str] = mapped_column(String(40), default="")
    build_hours: Mapped[int] = mapped_column(default=3)
    keywords: Mapped[list[Any]] = mapped_column(default=list, server_default=text("'[]'::jsonb"))
    connections: Mapped[list[Any]] = mapped_column(default=list, server_default=text("'[]'::jsonb"))
    resources: Mapped[list[Any]] = mapped_column(default=list, server_default=text("'[]'::jsonb"))
    art: Mapped[str] = mapped_column(String(30), default="robot")
    image_url: Mapped[str | None] = mapped_column(String(500))
    is_featured: Mapped[bool] = mapped_column(default=False)
    is_published: Mapped[bool] = mapped_column(default=True)
    items: Mapped[list["ProjectTemplateItem"]] = relationship(cascade="all, delete-orphan",
                                                              order_by="ProjectTemplateItem.position", lazy="selectin")


class ProjectTemplateItem(Row, Base):
    __tablename__ = "project_template_items"
    template_id: Mapped[int] = mapped_column(ForeignKey("project_templates.id", ondelete="CASCADE"), index=True)
    variant_id: Mapped[int | None] = mapped_column(ForeignKey("product_variants.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(240), default="", server_default="")  # what the build needs, while no product is linked
    qty: Mapped[int] = mapped_column(default=1)
    role: Mapped[str] = mapped_column(String(60), default="")
    reason: Mapped[str] = mapped_column(String(300), default="")
    is_optional: Mapped[bool] = mapped_column(default=False)
    position: Mapped[int] = mapped_column(default=0)
    variant: Mapped[ProductVariant | None] = relationship(lazy="joined")

    @property
    def on_sale(self) -> bool:
        return bool(self.variant and self.variant.is_active and self.variant.product.status == "active")


class SavedProject(Row, Base):
    __tablename__ = "saved_projects"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(160))
    inputs: Mapped[dict[str, Any]] = mapped_column(default=dict)
    items: Mapped[list[Any]] = mapped_column(default=list)  # [{variant_id, qty}] and nothing priced
    notes: Mapped[dict[str, Any]] = mapped_column(default=dict)


class AIConversation(Row, Base):
    __tablename__ = "ai_conversations"
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), index=True)
    title: Mapped[str] = mapped_column(String(160), default="")
    messages: Mapped[list["AIMessage"]] = relationship(cascade="all, delete-orphan", order_by="AIMessage.id")


class AIMessage(Row, Base):
    __tablename__ = "ai_messages"
    conversation_id: Mapped[int] = mapped_column(ForeignKey("ai_conversations.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(10))
    content: Mapped[str] = mapped_column(Text)
    data: Mapped[dict[str, Any]] = mapped_column(default=dict)


class KnowledgeDoc(Row, Base):
    """Source for retrieval. Only approved documents are ever shown to the assistant."""
    __tablename__ = "knowledge_docs"
    title: Mapped[str] = mapped_column(String(200))
    kind: Mapped[str] = mapped_column(String(20), default="tutorial")  # datasheet | manual | tutorial | policy
    product_id: Mapped[int | None] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), index=True)
    source_url: Mapped[str] = mapped_column(String(500), default="")
    body: Mapped[str] = mapped_column(Text)
    is_approved: Mapped[bool] = mapped_column(default=False)
    chunks: Mapped[list["KnowledgeChunk"]] = relationship(cascade="all, delete-orphan")


class KnowledgeChunk(Row, Base):
    __tablename__ = "knowledge_chunks"
    doc_id: Mapped[int] = mapped_column(ForeignKey("knowledge_docs.id", ondelete="CASCADE"), index=True)
    position: Mapped[int]
    content: Mapped[str] = mapped_column(Text)
    search_vector: Mapped[Any | None] = mapped_column(TSVECTOR)
    __table_args__ = (Index("ix_knowledge_chunks_vector", "search_vector", postgresql_using="gin"),)


class AIDraft(Row, Base):
    """AI output waiting for a person. Nothing here is live until someone with permission approves it."""
    __tablename__ = "ai_drafts"
    kind: Mapped[str] = mapped_column(String(30))
    entity_id: Mapped[int | None]
    content: Mapped[dict[str, Any]]
    status: Mapped[str] = mapped_column(String(10), default="pending", index=True)
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    decided_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


class Campaign(Row, Base):
    __tablename__ = "campaigns"
    name: Mapped[str] = mapped_column(String(120))
    subject: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text)
    audience: Mapped[str] = mapped_column(String(20), default="newsletter")  # newsletter | customers
    status: Mapped[str] = mapped_column(String(10), default="draft")  # draft | queued
    queued_count: Mapped[int] = mapped_column(default=0)
