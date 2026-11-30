"""Wire format between connector and backend. Kept deliberately flat."""
from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Entity = Literal["company", "ledger_groups", "ledgers", "stock_groups", "stock_items", "vouchers"]


class _Base(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)


class CompanyIn(_Base):
    tally_name: str
    display_name: str | None = None
    gstin: str | None = None
    state: str | None = None
    books_from: date | None = None
    fy_start: date | None = None


class LedgerGroupIn(_Base):
    name: str
    parent: str | None = None
    guid: str | None = None


class LedgerIn(_Base):
    name: str
    guid: str | None = None
    parent: str | None = None
    gstin: str | None = None
    phone: str | None = None
    email: str | None = None
    contact: str | None = None
    address: str | None = None
    state: str | None = None
    opening_balance: float = 0
    closing_balance: float = 0
    balance_as_on: date | None = None
    is_billwise: bool = False
    credit_period_days: int | None = None
    alter_id: int = 0


class StockGroupIn(_Base):
    name: str
    parent: str | None = None
    guid: str | None = None


class StockItemIn(_Base):
    name: str
    guid: str | None = None
    parent: str | None = None
    category: str | None = None
    uom: str | None = None
    hsn: str | None = None
    gst_rate: float | None = None
    closing_qty: float = 0
    closing_value: float = 0
    opening_qty: float = 0
    opening_value: float = 0
    reorder_level: float | None = None
    alter_id: int = 0


class VoucherLineIn(_Base):
    ledger_name: str
    amount: float = 0
    is_debit: bool = False
    is_party: bool = False


class VoucherItemIn(_Base):
    stock_item: str
    qty: float = 0
    rate: float = 0
    amount: float = 0
    uom: str | None = None
    godown: str | None = None
    hsn: str | None = None
    gst_rate: float | None = None


class BillIn(_Base):
    ledger_name: str
    bill_name: str
    bill_type: str = "New Ref"
    amount: float = 0


class VoucherIn(_Base):
    guid: str
    alter_id: int = 0
    master_id: int | None = None
    date: date
    voucher_type: str
    number: str | None = None
    reference: str | None = None
    party_ledger: str | None = None
    narration: str | None = None
    amount: float = 0
    place_of_supply: str | None = None
    is_cancelled: bool = False
    is_optional: bool = False
    lines: list[VoucherLineIn] = Field(default_factory=list)
    items: list[VoucherItemIn] = Field(default_factory=list)
    bills: list[BillIn] = Field(default_factory=list)


ENTITY_SCHEMAS: dict[str, type[BaseModel]] = {
    "company": CompanyIn,
    "ledger_groups": LedgerGroupIn,
    "ledgers": LedgerIn,
    "stock_groups": StockGroupIn,
    "stock_items": StockItemIn,
    "vouchers": VoucherIn,
}


class SyncBatch(BaseModel):
    model_config = ConfigDict(extra="ignore")

    entity: Entity
    records: list[dict]
    watermark: int = 0
    full: bool = False
    connector_version: str | None = None


class SyncResult(BaseModel):
    entity: str
    accepted: int
    skipped: int
    watermark: int
    server_time: str
