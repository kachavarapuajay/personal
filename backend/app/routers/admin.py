"""Owner-only administration: companies, connector tokens, usage stats."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from opentally_core import Company, Ledger, OutboxEntry, StockItem, Voucher

from ..deps import current_user, get_db, require
from ..security import new_token, token_hash

router = APIRouter()


class CompanyIn(BaseModel):
    tally_name: str
    display_name: str | None = None
    gstin: str | None = None
    state: str | None = None
    sync_mode: str = "cloud"


class CompanyPatch(BaseModel):
    display_name: str | None = None
    is_active: bool | None = None
    sync_mode: str | None = None


@router.get("/companies")
def list_companies(
    db: Session = Depends(get_db), _=Depends(require("*"))
) -> dict:
    rows = db.execute(select(Company).order_by(Company.created_at)).scalars().all()
    return {
        "companies": [
            {
                "id": c.id, "tally_name": c.tally_name, "display_name": c.display_name,
                "gstin": c.gstin, "is_active": c.is_active, "sync_mode": c.sync_mode,
                "last_sync_at": c.last_sync_at.isoformat() if c.last_sync_at else None,
                "last_sync_status": c.last_sync_status,
            }
            for c in rows
        ]
    }


@router.post("/companies", status_code=status.HTTP_201_CREATED)
def create_company(
    body: CompanyIn, db: Session = Depends(get_db), _=Depends(require("*"))
) -> dict:
    exists = db.execute(select(Company).where(Company.tally_name == body.tally_name)).scalar_one_or_none()
    if exists:
        raise HTTPException(status.HTTP_409_CONFLICT, "company already registered; rotate its token instead")
    token = new_token(32)
    company = Company(
        id=new_token(12).replace("-", "").replace("_", "")[:24],
        tally_name=body.tally_name,
        display_name=body.display_name or body.tally_name,
        gstin=body.gstin,
        state=body.state,
        sync_mode=body.sync_mode,
        token_hash=token_hash(token),
    )
    db.add(company)
    db.commit()
    return {"id": company.id, "token": token, "note": "Store this token in the connector; it is shown once."}


@router.post("/companies/{company_id}/rotate-token")
def rotate_token(
    company_id: str, db: Session = Depends(get_db), _=Depends(require("*"))
) -> dict:
    company = db.get(Company, company_id)
    if company is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "company not found")
    token = new_token(32)
    company.token_hash = token_hash(token)
    db.commit()
    return {"id": company.id, "token": token}


@router.patch("/companies/{company_id}")
def patch_company(
    company_id: str, body: CompanyPatch, db: Session = Depends(get_db), _=Depends(require("*"))
) -> dict:
    company = db.get(Company, company_id)
    if company is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "company not found")
    for field in ("display_name", "is_active", "sync_mode"):
        value = getattr(body, field)
        if value is not None:
            setattr(company, field, value)
    db.commit()
    return {"id": company.id, "is_active": company.is_active, "sync_mode": company.sync_mode}


@router.get("/stats")
def stats(db: Session = Depends(get_db), _=Depends(require("*"))) -> dict:
    def count(model, company_id=None):
        q = select(func.count()).select_from(model)
        if company_id:
            q = q.where(model.company_id == company_id)
        return db.execute(q).scalar_one()

    companies = db.execute(select(Company)).scalars().all()
    return {
        "companies": len(companies),
        "ledgers": count(Ledger),
        "stock_items": count(StockItem),
        "vouchers": count(Voucher),
        "outbox_pending": db.execute(
            select(func.count()).select_from(OutboxEntry).where(OutboxEntry.status.in_(("pending", "sent")))
        ).scalar_one(),
    }
