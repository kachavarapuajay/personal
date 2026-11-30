"""Outstanding payment reminders with ready-to-share WhatsApp / email / SMS text."""
from __future__ import annotations

from datetime import date, datetime, timezone
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from opentally_core import Company, Ledger, Reminder
from opentally_core import analytics as A
from opentally_core.reminders import build_message, share_links

from ..deps import current_company, get_db, require

router = APIRouter()


class ReminderIn(BaseModel):
    party: str
    channel: str = "whatsapp"  # whatsapp | email | sms
    message: str | None = None
    include_bills: bool = True
    bank_details: str | None = None


@router.post("/reminders", status_code=status.HTTP_201_CREATED)
def create_reminder(
    body: ReminderIn,
    company: Company = Depends(current_company),
    db: Session = Depends(get_db),
    _=Depends(require("reminders")),
) -> dict:
    if body.channel not in ("whatsapp", "email", "sms"):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "channel must be whatsapp, email or sms")
    party = db.execute(
        select(Ledger).where(Ledger.company_id == company.id, Ledger.name == body.party)
    ).scalar_one_or_none()
    if party is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "party not found")

    as_on = date.today()
    ageing = A.outstanding(db, company.id, as_on, "receivable")
    mine = next((p for p in ageing["parties"] if p["party"] == party.name), None)
    amount = mine["amount"] if mine else abs(float(party.closing_balance or 0))
    bills = mine["bills"] if mine else []
    text = body.message or build_message(
        company_name=company.display_name or company.tally_name,
        party_name=party.name,
        amount=amount,
        as_on=as_on,
        bills=bills,
        include_bills=body.include_bills,
        bank_details=body.bank_details,
    )

    reminder = Reminder(
        company_id=company.id, party_ledger=party.name, channel=body.channel,
        message=text, amount=amount, bills=bills, status="draft",
    )
    db.add(reminder)
    db.commit()
    return {
        "id": reminder.id,
        "party": reminder.party_ledger,
        "amount": amount,
        "message": text,
        "links": share_links(
            channel=body.channel, phone=party.phone, email=party.email, text=text
        ),
        "status": reminder.status,
    }


@router.get("/reminders")
def list_reminders(
    limit: int = 100,
    company: Company = Depends(current_company),
    db: Session = Depends(get_db),
    _=Depends(require("reminders")),
) -> dict:
    rows = db.execute(
        select(Reminder).where(Reminder.company_id == company.id).order_by(Reminder.id.desc()).limit(limit)
    ).scalars().all()
    return {
        "reminders": [
            {
                "id": r.id, "party": r.party_ledger, "channel": r.channel, "amount": float(r.amount),
                "status": r.status, "created_at": r.created_at.isoformat(),
                "sent_at": r.sent_at.isoformat() if r.sent_at else None, "message": r.message,
            }
            for r in rows
        ]
    }


@router.post("/reminders/{reminder_id}/mark-sent")
def mark_sent(
    reminder_id: int,
    company: Company = Depends(current_company),
    db: Session = Depends(get_db),
    _=Depends(require("reminders")),
) -> dict:
    reminder = db.get(Reminder, reminder_id)
    if reminder is None or reminder.company_id != company.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "reminder not found")
    reminder.status = "sent"
    reminder.sent_at = datetime.now(timezone.utc)
    db.commit()
    return {"id": reminder.id, "status": reminder.status}
