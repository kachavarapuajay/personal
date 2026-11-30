"""Endpoints used only by the Windows connector."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from opentally_core import AppUser, Company, OutboxEntry
from opentally_core.schemas import SyncBatch
from opentally_core.sync import SyncError, apply_batch, get_cursor

from ..config import settings
from ..deps import connector_company, current_user, get_db
from ..security import new_token, token_hash

router = APIRouter()

CONNECTOR_VERSION_MIN = "0.1.0"


class RegisterIn(BaseModel):
    tally_name: str
    display_name: str | None = None
    gstin: str | None = None
    state: str | None = None
    setup_key: str
    connector_version: str | None = None


class RegisterOut(BaseModel):
    company_id: str
    token: str
    display_name: str
    sync_mode: str


class TokenRequest(BaseModel):
    """Used by the connector's setup wizard: a signed-in owner authorises a PC."""

    tally_name: str
    display_name: str | None = None
    gstin: str | None = None
    state: str | None = None


class OutboxResultIn(BaseModel):
    status: str  # imported | failed
    tally_voucher_number: str | None = None
    error: str | None = None


class HeartbeatIn(BaseModel):
    status: str = "ok"
    connector_version: str | None = None
    tally_reachable: bool = True
    message: str | None = None


def _issue_token(
    db: Session,
    tally_name: str,
    display_name: str | None = None,
    gstin: str | None = None,
    state: str | None = None,
) -> tuple[Company, str]:
    """Create or refresh a company and hand back a fresh connector token."""
    company = db.execute(
        select(Company).where(Company.tally_name == tally_name)
    ).scalar_one_or_none()
    token = new_token(32)
    if company is None:
        company = Company(
            id=new_token(12).replace("-", "").replace("_", "")[:24],
            tally_name=tally_name,
            display_name=display_name or tally_name,
            gstin=gstin,
            state=state,
        )
        db.add(company)
    else:
        company.display_name = display_name or company.display_name
        company.gstin = gstin or company.gstin
        company.state = state or company.state
    company.token_hash = token_hash(token)
    company.is_active = True
    db.commit()
    return company, token


@router.post("/token")
def mint_token(
    body: TokenRequest,
    user: AppUser = Depends(current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Authorise this PC from the app's own login — no setup key to type.

    The owner signs in with the same email and password used on the phone, and
    the connector gets a per-company token.
    """
    if user.role not in ("owner", "manager"):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "only an owner or manager can authorise a connector"
        )
    company, token = _issue_token(
        db, body.tally_name, body.display_name, body.gstin, body.state
    )
    if user.company_id is None:  # first company for this account
        user.company_id = company.id
        db.commit()
    return {
        "company_id": company.id,
        "token": token,
        "display_name": company.display_name,
    }


@router.post("/register", response_model=RegisterOut)
def register(body: RegisterIn, db: Session = Depends(get_db)) -> RegisterOut:
    """Exchange the shared setup key for a per-company token.

    Re-registering an existing company rotates its token, which is how you
    recover a lost connector install.
    """
    if body.setup_key != settings.setup_key:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "bad setup key")

    company, token = _issue_token(
        db, body.tally_name, body.display_name, body.gstin, body.state
    )
    return RegisterOut(
        company_id=company.id,
        token=token,
        display_name=company.display_name,
        sync_mode=company.sync_mode,
    )


@router.post("/sync")
def sync(body: SyncBatch, company: Company = Depends(connector_company), db: Session = Depends(get_db)) -> dict:
    try:
        accepted, skipped = apply_batch(
            db, company, body.entity, body.records, watermark=body.watermark, full=body.full
        )
        db.commit()
    except SyncError as exc:
        db.rollback()
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc))
    cursor = get_cursor(db, company.id, body.entity)
    return {
        "entity": body.entity,
        "accepted": accepted,
        "skipped": skipped,
        "watermark": cursor.watermark,
        "server_time": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/cursors")
def cursors(company: Company = Depends(connector_company), db: Session = Depends(get_db)) -> dict:
    from opentally_core import SyncCursor

    rows = db.execute(select(SyncCursor).where(SyncCursor.company_id == company.id)).scalars().all()
    return {
        "company": company.tally_name,
        "last_sync_at": company.last_sync_at.isoformat() if company.last_sync_at else None,
        "entities": [
            {"entity": r.entity, "watermark": r.watermark, "rows": r.rows_synced} for r in rows
        ],
    }


@router.get("/outbox")
def pending_outbox(
    limit: int = Query(default=10, le=50),
    company: Company = Depends(connector_company),
    db: Session = Depends(get_db),
) -> dict:
    """Hand pending app-created vouchers to the connector for import into Tally."""
    rows = db.execute(
        select(OutboxEntry)
        .where(OutboxEntry.company_id == company.id, OutboxEntry.status.in_(("pending", "sent")))
        .order_by(OutboxEntry.id)
        .limit(limit)
    ).scalars().all()
    for row in rows:
        if row.status == "pending":
            row.status = "sent"
            row.attempts += 1
    db.commit()
    return {
        "entries": [
            {
                "id": r.id,
                "kind": r.kind,
                "payload": r.payload,
                "attempts": r.attempts,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ]
    }


@router.post("/outbox/{entry_id}/result")
def outbox_result(
    entry_id: int,
    body: OutboxResultIn,
    company: Company = Depends(connector_company),
    db: Session = Depends(get_db),
) -> dict:
    entry = db.get(OutboxEntry, entry_id)
    if entry is None or entry.company_id != company.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "outbox entry not found")
    if body.status not in ("imported", "failed"):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "status must be imported or failed")
    entry.status = body.status
    entry.tally_voucher_number = body.tally_voucher_number
    entry.error = body.error
    entry.processed_at = datetime.now(timezone.utc)
    db.commit()
    return {"id": entry.id, "status": entry.status}


@router.post("/heartbeat")
def heartbeat(
    body: HeartbeatIn, company: Company = Depends(connector_company), db: Session = Depends(get_db)
) -> dict:
    company.last_sync_status = body.status
    db.commit()
    return {"ok": True, "server_time": datetime.now(timezone.utc).isoformat()}
