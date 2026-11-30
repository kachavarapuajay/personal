from __future__ import annotations

from datetime import date, datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

MONEY = Numeric(18, 2)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Company(Base):
    """One Tally company. Created by the connector when it registers."""

    __tablename__ = "companies"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    tally_name: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    display_name: Mapped[str] = mapped_column(String(255), default="")
    gstin: Mapped[str | None] = mapped_column(String(20))
    state: Mapped[str | None] = mapped_column(String(80))
    books_from: Mapped[date | None] = mapped_column(Date)
    fy_start: Mapped[date | None] = mapped_column(Date)
    currency: Mapped[str] = mapped_column(String(8), default="INR")
    sync_mode: Mapped[str] = mapped_column(String(16), default="cloud")  # cloud | lan
    token_hash: Mapped[str | None] = mapped_column(String(128))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    last_sync_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_sync_status: Mapped[str | None] = mapped_column(String(32))


class SyncCursor(Base):
    """High-water mark per entity so the connector only sends new records."""

    __tablename__ = "sync_cursors"
    __table_args__ = (UniqueConstraint("company_id", "entity", name="uq_cursor"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"), index=True)
    entity: Mapped[str] = mapped_column(String(32))
    watermark: Mapped[int] = mapped_column(Integer, default=0)
    rows_synced: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)


class LedgerGroup(Base):
    __tablename__ = "ledger_groups"
    __table_args__ = (UniqueConstraint("company_id", "name", name="uq_group_name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(255), index=True)
    parent: Mapped[str | None] = mapped_column(String(255))
    guid: Mapped[str | None] = mapped_column(String(64))


class Ledger(Base):
    __tablename__ = "ledgers"
    __table_args__ = (
        UniqueConstraint("company_id", "name", name="uq_ledger_name"),
        Index("ix_ledger_company_parent", "company_id", "parent"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"), index=True)
    guid: Mapped[str | None] = mapped_column(String(64), index=True)
    name: Mapped[str] = mapped_column(String(255), index=True)
    parent: Mapped[str | None] = mapped_column(String(255), index=True)
    gstin: Mapped[str | None] = mapped_column(String(20))
    phone: Mapped[str | None] = mapped_column(String(40))
    email: Mapped[str | None] = mapped_column(String(255))
    contact: Mapped[str | None] = mapped_column(String(255))
    address: Mapped[str | None] = mapped_column(Text)
    state: Mapped[str | None] = mapped_column(String(80))
    opening_balance: Mapped[float] = mapped_column(MONEY, default=0)
    closing_balance: Mapped[float] = mapped_column(MONEY, default=0)
    balance_as_on: Mapped[date | None] = mapped_column(Date)
    is_billwise: Mapped[bool] = mapped_column(Boolean, default=False)
    credit_period_days: Mapped[int | None] = mapped_column(Integer)
    alter_id: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)


class StockGroup(Base):
    __tablename__ = "stock_groups"
    __table_args__ = (UniqueConstraint("company_id", "name", name="uq_stock_group"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(255))
    parent: Mapped[str | None] = mapped_column(String(255))
    guid: Mapped[str | None] = mapped_column(String(64))


class StockItem(Base):
    __tablename__ = "stock_items"
    __table_args__ = (UniqueConstraint("company_id", "name", name="uq_item_name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"), index=True)
    guid: Mapped[str | None] = mapped_column(String(64), index=True)
    name: Mapped[str] = mapped_column(String(255), index=True)
    parent: Mapped[str | None] = mapped_column(String(255))
    category: Mapped[str | None] = mapped_column(String(255))
    uom: Mapped[str | None] = mapped_column(String(32))
    hsn: Mapped[str | None] = mapped_column(String(16))
    gst_rate: Mapped[float | None] = mapped_column(Float)
    closing_qty: Mapped[float] = mapped_column(Float, default=0)
    closing_value: Mapped[float] = mapped_column(MONEY, default=0)
    opening_qty: Mapped[float] = mapped_column(Float, default=0)
    opening_value: Mapped[float] = mapped_column(MONEY, default=0)
    reorder_level: Mapped[float | None] = mapped_column(Float)
    alter_id: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)


class Voucher(Base):
    __tablename__ = "vouchers"
    __table_args__ = (
        UniqueConstraint("company_id", "guid", name="uq_voucher_guid"),
        Index("ix_voucher_company_date", "company_id", "date"),
        Index("ix_voucher_party", "company_id", "party_ledger"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"), index=True)
    guid: Mapped[str] = mapped_column(String(64), index=True)
    alter_id: Mapped[int] = mapped_column(Integer, default=0)
    master_id: Mapped[int | None] = mapped_column(Integer)
    date: Mapped[date] = mapped_column(Date, index=True)
    voucher_type: Mapped[str] = mapped_column(String(64), index=True)
    number: Mapped[str | None] = mapped_column(String(64))
    reference: Mapped[str | None] = mapped_column(String(128))
    party_ledger: Mapped[str | None] = mapped_column(String(255), index=True)
    narration: Mapped[str | None] = mapped_column(Text)
    amount: Mapped[float] = mapped_column(MONEY, default=0)
    place_of_supply: Mapped[str | None] = mapped_column(String(80))
    is_cancelled: Mapped[bool] = mapped_column(Boolean, default=False)
    is_optional: Mapped[bool] = mapped_column(Boolean, default=False)
    created_by_app: Mapped[bool] = mapped_column(Boolean, default=False)
    synced_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    lines: Mapped[list["VoucherLine"]] = relationship(
        back_populates="voucher", cascade="all, delete-orphan", lazy="selectin"
    )
    items: Mapped[list["VoucherItemLine"]] = relationship(
        back_populates="voucher", cascade="all, delete-orphan", lazy="selectin"
    )
    bills: Mapped[list["BillAllocation"]] = relationship(
        back_populates="voucher", cascade="all, delete-orphan", lazy="selectin"
    )


class VoucherLine(Base):
    __tablename__ = "voucher_lines"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    voucher_id: Mapped[int] = mapped_column(ForeignKey("vouchers.id", ondelete="CASCADE"), index=True)
    ledger_name: Mapped[str] = mapped_column(String(255), index=True)
    amount: Mapped[float] = mapped_column(MONEY, default=0)
    is_debit: Mapped[bool] = mapped_column(Boolean, default=False)
    is_party: Mapped[bool] = mapped_column(Boolean, default=False)

    voucher: Mapped[Voucher] = relationship(back_populates="lines")


class VoucherItemLine(Base):
    __tablename__ = "voucher_item_lines"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    voucher_id: Mapped[int] = mapped_column(ForeignKey("vouchers.id", ondelete="CASCADE"), index=True)
    stock_item: Mapped[str] = mapped_column(String(255), index=True)
    qty: Mapped[float] = mapped_column(Float, default=0)
    rate: Mapped[float] = mapped_column(MONEY, default=0)
    amount: Mapped[float] = mapped_column(MONEY, default=0)
    uom: Mapped[str | None] = mapped_column(String(32))
    godown: Mapped[str | None] = mapped_column(String(128))
    hsn: Mapped[str | None] = mapped_column(String(16))
    gst_rate: Mapped[float | None] = mapped_column(Float)

    voucher: Mapped[Voucher] = relationship(back_populates="items")


class BillAllocation(Base):
    """Bill-wise reference from Tally, used for receivables ageing."""

    __tablename__ = "bill_allocations"
    __table_args__ = (Index("ix_bill_company_ledger", "company_id", "ledger_name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"), index=True)
    voucher_id: Mapped[int] = mapped_column(ForeignKey("vouchers.id", ondelete="CASCADE"), index=True)
    ledger_name: Mapped[str] = mapped_column(String(255), index=True)
    bill_name: Mapped[str] = mapped_column(String(255), index=True)
    bill_type: Mapped[str] = mapped_column(String(32))  # New Ref | Agst Ref | Advance | On Account
    amount: Mapped[float] = mapped_column(MONEY, default=0)

    voucher: Mapped[Voucher] = relationship(back_populates="bills")


class AppUser(Base):
    __tablename__ = "app_users"
    __table_args__ = (UniqueConstraint("email", name="uq_user_email"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), index=True)
    name: Mapped[str] = mapped_column(String(120), default="")
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(32), default="owner")  # owner|manager|salesperson|auditor
    company_id: Mapped[str | None] = mapped_column(ForeignKey("companies.id", ondelete="SET NULL"))
    permissions: Mapped[dict | None] = mapped_column(JSON)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime)


class Device(Base):
    __tablename__ = "devices"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("app_users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120), default="")
    platform: Mapped[str] = mapped_column(String(32), default="android")
    push_token: Mapped[str | None] = mapped_column(String(255))
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class OutboxEntry(Base):
    """A voucher created in the app, waiting to be pushed into Tally."""

    __tablename__ = "outbox"
    __table_args__ = (
        UniqueConstraint("company_id", "client_id", name="uq_outbox_client_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # Generated on the phone so an offline retry cannot create a second voucher.
    client_id: Mapped[str | None] = mapped_column(String(64), index=True)
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"), index=True)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("app_users.id", ondelete="SET NULL"))
    kind: Mapped[str] = mapped_column(String(32))  # sales_order | sales_invoice | receipt | payment | ...
    payload: Mapped[dict] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(16), default="pending", index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    tally_voucher_number: Mapped[str | None] = mapped_column(String(64))
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime)


class Reminder(Base):
    __tablename__ = "reminders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"), index=True)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("app_users.id", ondelete="SET NULL"))
    party_ledger: Mapped[str] = mapped_column(String(255), index=True)
    channel: Mapped[str] = mapped_column(String(16), default="email")  # email | whatsapp | sms
    message: Mapped[str] = mapped_column(Text, default="")
    amount: Mapped[float] = mapped_column(MONEY, default=0)
    bills: Mapped[list | None] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(16), default="draft")  # draft|sent|failed
    sent_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Visit(Base):
    """Sales-team check-in / check-out at a customer with GPS."""

    __tablename__ = "visits"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("app_users.id", ondelete="SET NULL"))
    party_ledger: Mapped[str] = mapped_column(String(255), index=True)
    check_in_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    check_out_at: Mapped[datetime | None] = mapped_column(DateTime)
    lat: Mapped[float | None] = mapped_column(Float)
    lng: Mapped[float | None] = mapped_column(Float)
    notes: Mapped[str | None] = mapped_column(Text)
    photo_url: Mapped[str | None] = mapped_column(String(500))


class FollowUp(Base):
    __tablename__ = "follow_ups"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"), index=True)
    assigned_to: Mapped[int | None] = mapped_column(ForeignKey("app_users.id", ondelete="SET NULL"))
    party_ledger: Mapped[str] = mapped_column(String(255), index=True)
    due_at: Mapped[datetime] = mapped_column(DateTime)
    note: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16), default="open")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
