"""Read-only reporting API used by the Android app."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from opentally_core import Company, OutboxEntry, StockItem
from opentally_core import analytics as A

from ..deps import DateRange, current_company, current_user, get_db, require
from ..security import permissions_for

router = APIRouter()


@router.get("/bootstrap")
def bootstrap(
    company: Company = Depends(current_company),
    db: Session = Depends(get_db),
    user=Depends(current_user),
) -> dict:
    items = db.execute(select(StockItem).where(StockItem.company_id == company.id)).scalars().all()
    pending = db.execute(
        select(OutboxEntry).where(
            OutboxEntry.company_id == company.id, OutboxEntry.status.in_(("pending", "sent"))
        )
    ).scalars().all()
    return {
        "company": {
            "id": company.id,
            "name": company.display_name or company.tally_name,
            "tally_name": company.tally_name,
            "gstin": company.gstin,
            "state": company.state,
            "sync_mode": company.sync_mode,
            "last_sync_at": company.last_sync_at.isoformat() if company.last_sync_at else None,
            "last_sync_status": company.last_sync_status,
        },
        "user": {"id": user.id, "name": user.name, "role": user.role,
                 "permissions": permissions_for(user.role, user.permissions)},
        "counts": {"stock_items": len(items), "pending_entries": len(pending)},
        "currency": company.currency or "INR",
    }


@router.get("/dashboard")
def dashboard(
    rng: DateRange = Depends(),
    company: Company = Depends(current_company),
    db: Session = Depends(get_db),
    _=Depends(require("dashboard")),
) -> dict:
    return A.dashboard(db, company.id, rng.start, rng.end)


@router.get("/outstanding")
def outstanding(
    side: str = Query(default="receivable", pattern="^(receivable|payable)$"),
    as_on: date | None = None,
    search: str | None = None,
    company: Company = Depends(current_company),
    db: Session = Depends(get_db),
    _=Depends(require("parties")),
) -> dict:
    return A.outstanding(db, company.id, as_on or date.today(), side, search=search)


@router.get("/parties")
def parties(
    side: str | None = Query(default=None, pattern="^(receivable|payable)$"),
    search: str | None = None,
    limit: int = Query(default=100, le=500),
    company: Company = Depends(current_company),
    db: Session = Depends(get_db),
    _=Depends(require("parties")),
) -> dict:
    return {"parties": A.parties(db, company.id, side, search, limit)}


@router.get("/parties/{party}")
def party(
    party: str,
    as_on: date | None = None,
    company: Company = Depends(current_company),
    db: Session = Depends(get_db),
    _=Depends(require("parties")),
) -> dict:
    try:
        return A.party_360(db, company.id, party, as_on)
    except A.NotFound as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc))


@router.get("/ledger/{ledger}")
def ledger(
    ledger: str,
    rng: DateRange = Depends(),
    company: Company = Depends(current_company),
    db: Session = Depends(get_db),
    _=Depends(require("ledger")),
) -> dict:
    try:
        return A.ledger_report(db, company.id, ledger, rng.start, rng.end)
    except A.NotFound as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc))


@router.get("/analysis")
def analysis(
    kind: str = Query(default="sales", pattern="^(sales|purchase)$"),
    group_by: str = Query(default="customer", pattern="^(customer|item|stock_group|ledger_group|month)$"),
    rng: DateRange = Depends(),
    limit: int = Query(default=50, le=500),
    company: Company = Depends(current_company),
    db: Session = Depends(get_db),
    _=Depends(require("reports")),
) -> dict:
    return A.analysis(db, company.id, rng.start, rng.end, kind, group_by, limit)


@router.get("/gst")
def gst(
    rng: DateRange = Depends(),
    company: Company = Depends(current_company),
    db: Session = Depends(get_db),
    _=Depends(require("gst")),
) -> dict:
    return A.gst_summary(db, company.id, rng.start, rng.end)


@router.get("/stock")
def stock(
    low_only: bool = False,
    limit: int | None = Query(default=None, le=1000),
    company: Company = Depends(current_company),
    db: Session = Depends(get_db),
    _=Depends(require("stock")),
) -> dict:
    return A.stock_summary(db, company.id, low_only, limit)


@router.get("/stock/movement")
def stock_movement(
    days: int = Query(default=30, ge=1, le=365),
    company: Company = Depends(current_company),
    db: Session = Depends(get_db),
    _=Depends(require("stock")),
) -> dict:
    return A.stock_movement(db, company.id, days)


@router.get("/daybook")
def daybook(
    rng: DateRange = Depends(),
    types: str | None = Query(default=None, description="Comma separated voucher types"),
    company: Company = Depends(current_company),
    db: Session = Depends(get_db),
    _=Depends(require("daybook")),
) -> dict:
    type_list = [t.strip() for t in types.split(",") if t.strip()] if types else None
    return A.daybook(db, company.id, rng.start, rng.end, type_list)


@router.get("/vouchers/{voucher_id}")
def voucher(
    voucher_id: int,
    company: Company = Depends(current_company),
    db: Session = Depends(get_db),
    _=Depends(require("daybook")),
) -> dict:
    try:
        return A.voucher_detail(db, company.id, voucher_id)
    except A.NotFound as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc))


@router.get("/orders/pending")
def orders_pending(
    company: Company = Depends(current_company),
    db: Session = Depends(get_db),
    _=Depends(require("reports")),
) -> dict:
    return A.orders_pending(db, company.id)


@router.get("/cash-bank")
def cash_bank(
    company: Company = Depends(current_company),
    db: Session = Depends(get_db),
    _=Depends(require("reports")),
) -> dict:
    return A.cash_bank(db, company.id)


@router.get("/expenses")
def expenses(
    rng: DateRange = Depends(),
    company: Company = Depends(current_company),
    db: Session = Depends(get_db),
    _=Depends(require("reports")),
) -> dict:
    return A.expense_analysis(db, company.id, rng.start, rng.end)


@router.get("/inactive/customers")
def inactive_customers(
    days: int = Query(default=60, ge=7, le=730),
    company: Company = Depends(current_company),
    db: Session = Depends(get_db),
    _=Depends(require("reports")),
) -> dict:
    return A.inactive_parties(db, company.id, days)


@router.get("/inactive/items")
def inactive_items(
    days: int = Query(default=30, ge=7, le=730),
    company: Company = Depends(current_company),
    db: Session = Depends(get_db),
    _=Depends(require("stock")),
) -> dict:
    return A.inactive_items(db, company.id, days)
