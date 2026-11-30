"""Vouchers created on the phone, queued for import into Tally by the connector."""
from __future__ import annotations

from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from opentally_core import Company, OutboxEntry

from ..deps import current_company, current_user, get_db, require

router = APIRouter()

KINDS = {
    "sales_order", "sales_invoice", "purchase_order", "purchase_invoice",
    "receipt", "payment", "journal", "delivery_note", "receipt_note",
    "ledger_create", "item_create",
}

PARTY_KINDS = KINDS - {"journal", "ledger_create", "item_create"}
ITEM_KINDS = {"sales_order", "sales_invoice", "purchase_order", "purchase_invoice",
              "delivery_note", "receipt_note"}


class EntryIn(BaseModel):
    kind: str
    payload: dict = Field(default_factory=dict)
    # Generated on the phone: retrying with the same id is a no-op.
    client_id: str | None = Field(default=None, max_length=64)


class CancelIn(BaseModel):
    reason: str | None = None


def validate_entry(kind: str, payload: dict) -> list[str]:
    errors: list[str] = []
    if kind not in KINDS:
        return [f"kind must be one of {sorted(KINDS)}"]
    if kind in PARTY_KINDS and not payload.get("party"):
        errors.append("party is required")
    if kind in ITEM_KINDS:
        items = payload.get("items") or []
        if not items:
            errors.append("at least one item is required")
        for idx, item in enumerate(items):
            if not item.get("item"):
                errors.append(f"items[{idx}].item is required")
            if item.get("qty") in (None, 0, "0"):
                errors.append(f"items[{idx}].qty must be greater than zero")
    if kind in ("receipt", "payment"):
        try:
            if float(payload.get("amount") or 0) <= 0:
                errors.append("amount must be greater than zero")
        except (TypeError, ValueError):
            errors.append("amount must be a number")
    if kind == "journal":
        lines = payload.get("lines") or []
        if len(lines) < 2:
            errors.append("journal needs at least two lines")
        debit = sum(float(l.get("amount") or 0) for l in lines if l.get("is_debit"))
        credit = sum(float(l.get("amount") or 0) for l in lines if not l.get("is_debit"))
        if abs(debit - credit) > 0.05:
            errors.append(f"journal is not balanced (debit {debit} vs credit {credit})")
    if kind == "ledger_create" and not payload.get("name"):
        errors.append("name is required")
    if kind == "item_create" and not payload.get("name"):
        errors.append("name is required")
    return errors


@router.post("/entries", status_code=status.HTTP_201_CREATED)
def create_entry(
    body: EntryIn,
    company: Company = Depends(current_company),
    db: Session = Depends(get_db),
    user=Depends(require("entries.create")),
) -> dict:
    if body.client_id:
        existing = db.execute(
            select(OutboxEntry).where(
                OutboxEntry.company_id == company.id,
                OutboxEntry.client_id == body.client_id,
            )
        ).scalar_one_or_none()
        if existing is not None:
            return {
                "id": existing.id,
                "kind": existing.kind,
                "status": existing.status,
                "duplicate": True,
                "message": "Already received.",
            }

    errors = validate_entry(body.kind, body.payload)
    if errors:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "; ".join(errors))
    payload = dict(body.payload)
    payload.setdefault("date", date.today().isoformat())
    payload["created_on_device"] = True
    entry = OutboxEntry(
        company_id=company.id,
        created_by=user.id,
        kind=body.kind,
        payload=payload,
        status="pending",
        client_id=body.client_id,
    )
    db.add(entry)
    db.commit()
    return {"id": entry.id, "kind": entry.kind, "status": entry.status,
            "message": "Queued. It will reach Tally on the next connector sync."}


@router.get("/entries")
def list_entries(
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, le=200),
    company: Company = Depends(current_company),
    db: Session = Depends(get_db),
    _=Depends(require("entries.view")),
) -> dict:
    q = select(OutboxEntry).where(OutboxEntry.company_id == company.id)
    if status_filter:
        q = q.where(OutboxEntry.status == status_filter)
    rows = db.execute(q.order_by(OutboxEntry.id.desc()).limit(limit)).scalars().all()
    return {
        "entries": [
            {
                "id": r.id, "kind": r.kind, "status": r.status, "payload": r.payload,
                "attempts": r.attempts, "error": r.error,
                "tally_voucher_number": r.tally_voucher_number,
                "created_at": r.created_at.isoformat(),
                "processed_at": r.processed_at.isoformat() if r.processed_at else None,
            }
            for r in rows
        ]
    }


@router.post("/entries/{entry_id}/cancel")
def cancel_entry(
    entry_id: int,
    body: CancelIn,
    company: Company = Depends(current_company),
    db: Session = Depends(get_db),
    _=Depends(require("entries.create")),
) -> dict:
    entry = db.get(OutboxEntry, entry_id)
    if entry is None or entry.company_id != company.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "entry not found")
    if entry.status == "imported":
        raise HTTPException(status.HTTP_409_CONFLICT, "already imported into Tally; cancel it in Tally")
    entry.status = "cancelled"
    entry.error = body.reason or "cancelled from app"
    entry.processed_at = datetime.now(timezone.utc)
    db.commit()
    return {"id": entry.id, "status": entry.status}
