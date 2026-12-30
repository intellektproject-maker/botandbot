from datetime import datetime
from typing import Any

from sqlalchemy import Column, ForeignKey, Index, String, Table, Text, func, text
from sqlalchemy.dialects.postgresql import INET
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from ..security.vault import Sealed, finder
from .base import Base, Row

role_permissions = Table("role_permissions", Base.metadata,
    Column("role_id", ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True),
    Column("permission_id", ForeignKey("permissions.id", ondelete="CASCADE"), primary_key=True))
user_roles = Table("user_roles", Base.metadata,
    Column("user_id", ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
    Column("role_id", ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True))


class Permission(Row, Base):
    __tablename__ = "permissions"
    code: Mapped[str] = mapped_column(String(60), unique=True)
    description: Mapped[str] = mapped_column(String(200), default="")


class Role(Row, Base):
    __tablename__ = "roles"
    name: Mapped[str] = mapped_column(String(60), unique=True)
    description: Mapped[str] = mapped_column(String(200), default="")
    is_system: Mapped[bool] = mapped_column(default=False)
    permissions: Mapped[list[Permission]] = relationship(secondary=role_permissions, lazy="selectin")


class User(Row, Base):
    __tablename__ = "users"
    email: Mapped[str] = mapped_column(String(254))
    password_hash: Mapped[str | None] = mapped_column(String(255))
    google_sub: Mapped[str | None] = mapped_column(String(64), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    phone: Mapped[str | None] = mapped_column(Sealed)
    phone_key: Mapped[str | None] = mapped_column(String(32), index=True)  # finds a user by the full number. See security/vault.py
    phone_verified_at: Mapped[datetime | None]
    email_verified_at: Mapped[datetime | None]
    is_active: Mapped[bool] = mapped_column(default=True)
    is_staff: Mapped[bool] = mapped_column(default=False)
    totp_secret: Mapped[str | None] = mapped_column(Sealed)
    recovery_codes: Mapped[list[Any]] = mapped_column(default=list, server_default=text("'[]'::jsonb"))  # hashes, each works once
    totp_enabled: Mapped[bool] = mapped_column(default=False)
    totp_last_step: Mapped[int | None]
    account_type: Mapped[str] = mapped_column(String(20), default="individual")  # individual | business
    company_name: Mapped[str | None] = mapped_column(String(160))
    gstin: Mapped[str | None] = mapped_column(String(15))
    preferences: Mapped[dict[str, Any]] = mapped_column(default=dict, server_default=text("'{}'::jsonb"))
    referral_code: Mapped[str] = mapped_column(String(12), unique=True)
    referred_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    last_active_at: Mapped[datetime | None]
    erase_after: Mapped[datetime | None]  # set when an unused account got its warning
    erased_at: Mapped[datetime | None]  # the person asked us to delete their data
    roles: Mapped[list[Role]] = relationship(secondary=user_roles, lazy="selectin")
    __table_args__ = (Index("uq_users_email_lower", func.lower(email), unique=True),)

    @validates("phone")
    def _phone(self, _: str, value: str | None) -> str | None:
        self.phone_key = finder(value)
        return value

    @property
    def permission_codes(self) -> set[str]:
        return {p.code for r in self.roles for p in r.permissions} if self.is_staff else set()


class UserSession(Row, Base):
    __tablename__ = "sessions"
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    expires_at: Mapped[datetime] = mapped_column(index=True)
    mfa_passed: Mapped[bool] = mapped_column(default=False)
    last_seen_at: Mapped[datetime | None]
    user_agent: Mapped[str] = mapped_column(String(255), default="")
    ip: Mapped[str | None] = mapped_column(INET)
    user: Mapped[User] = relationship(lazy="joined")


class AuthToken(Row, Base):
    """Single-use tokens and codes for email, phone and password changes. Only the hash is stored."""
    __tablename__ = "auth_tokens"
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    purpose: Mapped[str] = mapped_column(String(20))
    expires_at: Mapped[datetime]
    used_at: Mapped[datetime | None]
    tries: Mapped[int] = mapped_column(default=0, server_default="0")
    data: Mapped[str] = mapped_column(Sealed, default="", server_default="")  # the new email or phone that waits for proof


class Address(Row, Base):
    __tablename__ = "addresses"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    label: Mapped[str] = mapped_column(String(40), default="Home")
    name: Mapped[str] = mapped_column(String(120))
    phone: Mapped[str] = mapped_column(Sealed)
    line1: Mapped[str] = mapped_column(Sealed)
    line2: Mapped[str] = mapped_column(Sealed, default="")
    city: Mapped[str] = mapped_column(String(80))
    state_code: Mapped[str] = mapped_column(String(2))
    pincode: Mapped[str] = mapped_column(String(6))
    is_default: Mapped[bool] = mapped_column(default=False)


class AuditLog(Row, Base):
    __tablename__ = "audit_logs"
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    action: Mapped[str] = mapped_column(String(80), index=True)
    entity: Mapped[str] = mapped_column(String(60), default="")
    entity_id: Mapped[str] = mapped_column(String(60), default="")
    detail: Mapped[dict[str, Any]] = mapped_column(default=dict)
    ip: Mapped[str | None] = mapped_column(INET)
    actor: Mapped[User | None] = relationship(lazy="joined")
    note: Mapped[str] = mapped_column(Text, default="")


class Consent(Row, Base):
    """What a person agreed to or withdrew, when, and which text they saw. Append only, as proof under the DPDP Act."""
    __tablename__ = "consents"
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    subject: Mapped[str] = mapped_column(String(64), index=True)  # a fingerprint of the email, so the proof outlives the account
    purpose: Mapped[str] = mapped_column(String(30))  # terms | privacy | adult | marketing | cart_reminders | whatsapp | newsletter
    granted: Mapped[bool]
    notice_version: Mapped[str] = mapped_column(String(20), default="")
    source: Mapped[str] = mapped_column(String(30), default="")  # register | checkout | account | newsletter | unsubscribe | erasure
    ip: Mapped[str | None] = mapped_column(INET)


class SecurityEvent(Row, Base):
    """Failed sign-ins, refused requests and changes to access. Kept for 400 days."""
    __tablename__ = "security_events"
    kind: Mapped[str] = mapped_column(String(40), index=True)
    level: Mapped[str] = mapped_column(String(8), default="info")  # info | warn | high
    ip: Mapped[str | None] = mapped_column(INET, index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    path: Mapped[str] = mapped_column(String(200), default="")
    detail: Mapped[str] = mapped_column(String(200), default="")
    request_id: Mapped[str] = mapped_column(String(16), default="")
    user: Mapped[User | None] = relationship(lazy="joined")
