"""Applying a connector batch into the local database.

Idempotent by design: the connector can resend a batch after a network failure
without duplicating rows.
"""
from __future__ import annotations

from datetime import date, datetime, timezone

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import (
    BillAllocation,
    Company,
    Ledger,
    LedgerGroup,
    StockGroup,
    StockItem,
    SyncCursor,
    Voucher,
    VoucherItemLine,
    VoucherLine,
)
from .schemas import ENTITY_SCHEMAS
from .utils import money, num, parse_tally_date


class SyncError(ValueError):
    pass


def get_cursor(session: Session, company_id: str, entity: str) -> SyncCursor:
    cursor = session.execute(
        select(SyncCursor).where(SyncCursor.company_id == company_id, SyncCursor.entity == entity)
    ).scalar_one_or_none()
    if cursor is None:
        cursor = SyncCursor(company_id=company_id, entity=entity, watermark=0, rows_synced=0)
        session.add(cursor)
        session.flush()
    return cursor


def apply_batch(
    session: Session,
    company: Company,
    entity: str,
    records: list[dict],
    watermark: int = 0,
    full: bool = False,
) -> tuple[int, int]:
    """Return (accepted, skipped)."""
    if entity not in ENTITY_SCHEMAS:
        raise SyncError(f"unknown entity: {entity}")
    schema = ENTITY_SCHEMAS[entity]
    handler = {
        "company": _apply_company,
        "ledger_groups": _apply_ledger_groups,
        "ledgers": _apply_ledgers,
        "stock_groups": _apply_stock_groups,
        "stock_items": _apply_stock_items,
        "vouchers": _apply_vouchers,
    }[entity]

    accepted = skipped = 0
    parsed = []
    for raw in records:
        try:
            parsed.append(schema.model_validate(raw))
        except ValidationError:
            skipped += 1
    accepted = handler(session, company, parsed, full=full)

    cursor = get_cursor(session, company.id, entity)
    cursor.watermark = max(cursor.watermark, int(watermark or 0))
    cursor.rows_synced += accepted
    cursor.updated_at = datetime.now(timezone.utc)
    company.last_sync_at = datetime.now(timezone.utc)
    company.last_sync_status = "ok"
    session.flush()
    return accepted, skipped


def _apply_company(session, company: Company, rows, full=False) -> int:
    for row in rows:
        company.display_name = row.display_name or row.tally_name
        company.gstin = row.gstin or company.gstin
        company.state = row.state or company.state
        company.books_from = row.books_from or company.books_from
        company.fy_start = row.fy_start or company.fy_start
    return len(rows)


def _apply_ledger_groups(session, company, rows, full=False) -> int:
    existing = {
        g.name: g
        for g in session.execute(select(LedgerGroup).where(LedgerGroup.company_id == company.id)).scalars()
    }
    for row in rows:
        obj = existing.get(row.name)
        if obj is None:
            obj = LedgerGroup(company_id=company.id, name=row.name)
            session.add(obj)
        obj.parent = row.parent
        obj.guid = row.guid
    return len(rows)


def _apply_ledgers(session, company, rows, full=False) -> int:
    existing = {
        l.name: l
        for l in session.execute(select(Ledger).where(Ledger.company_id == company.id)).scalars()
    }
    for row in rows:
        obj = existing.get(row.name)
        if obj is None:
            obj = Ledger(company_id=company.id, name=row.name)
            session.add(obj)
            existing[row.name] = obj
        obj.guid = row.guid
        obj.parent = row.parent
        obj.gstin = row.gstin
        obj.phone = row.phone
        obj.email = row.email
        obj.contact = row.contact
        obj.address = row.address
        obj.state = row.state
        obj.opening_balance = money(row.opening_balance)
        obj.closing_balance = money(row.closing_balance)
        obj.balance_as_on = row.balance_as_on
        obj.is_billwise = row.is_billwise
        obj.credit_period_days = row.credit_period_days
        obj.alter_id = row.alter_id
    return len(rows)


def _apply_stock_groups(session, company, rows, full=False) -> int:
    existing = {
        g.name: g
        for g in session.execute(select(StockGroup).where(StockGroup.company_id == company.id)).scalars()
    }
    for row in rows:
        obj = existing.get(row.name)
        if obj is None:
            obj = StockGroup(company_id=company.id, name=row.name)
            session.add(obj)
        obj.parent = row.parent
        obj.guid = row.guid
    return len(rows)


def _apply_stock_items(session, company, rows, full=False) -> int:
    existing = {
        i.name: i
        for i in session.execute(select(StockItem).where(StockItem.company_id == company.id)).scalars()
    }
    for row in rows:
        obj = existing.get(row.name)
        if obj is None:
            obj = StockItem(company_id=company.id, name=row.name)
            session.add(obj)
            existing[row.name] = obj
        obj.guid = row.guid
        obj.parent = row.parent
        obj.category = row.category
        obj.uom = row.uom
        obj.hsn = row.hsn
        obj.gst_rate = row.gst_rate
        obj.closing_qty = num(row.closing_qty)
        obj.closing_value = money(row.closing_value)
        obj.opening_qty = num(row.opening_qty)
        obj.opening_value = money(row.opening_value)
        obj.reorder_level = row.reorder_level
        obj.alter_id = row.alter_id
    return len(rows)


def _apply_vouchers(session, company, rows, full=False) -> int:
    for row in rows:
        voucher = session.execute(
            select(Voucher).where(Voucher.company_id == company.id, Voucher.guid == row.guid)
        ).scalar_one_or_none()
        if voucher is None:
            voucher = Voucher(company_id=company.id, guid=row.guid)
            session.add(voucher)
        voucher.alter_id = row.alter_id
        voucher.master_id = row.master_id
        voucher.date = row.date
        voucher.voucher_type = row.voucher_type
        voucher.number = row.number
        voucher.reference = row.reference
        voucher.party_ledger = row.party_ledger
        voucher.narration = row.narration
        voucher.amount = money(row.amount)
        voucher.place_of_supply = row.place_of_supply
        voucher.is_cancelled = row.is_cancelled
        voucher.is_optional = row.is_optional
        voucher.synced_at = datetime.now(timezone.utc)
        session.flush()

        # Children are replaced wholesale: Tally's XML is the source of truth.
        voucher.lines.clear()
        voucher.items.clear()
        voucher.bills.clear()
        session.flush()
        for line in row.lines:
            voucher.lines.append(
                VoucherLine(
                    ledger_name=line.ledger_name,
                    amount=money(line.amount),
                    is_debit=line.is_debit,
                    is_party=line.is_party,
                )
            )
        for item in row.items:
            voucher.items.append(
                VoucherItemLine(
                    stock_item=item.stock_item,
                    qty=num(item.qty),
                    rate=money(item.rate),
                    amount=money(item.amount),
                    uom=item.uom,
                    godown=item.godown,
                    hsn=item.hsn,
                    gst_rate=item.gst_rate,
                )
            )
        for bill in row.bills:
            voucher.bills.append(
                BillAllocation(
                    company_id=company.id,
                    ledger_name=bill.ledger_name,
                    bill_name=bill.bill_name,
                    bill_type=bill.bill_type,
                    amount=money(bill.amount),
                )
            )
    return len(rows)
