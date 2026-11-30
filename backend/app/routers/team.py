"""Sales team: users, GPS visits and follow-up reminders."""
from __future__ import annotations

from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, EmailStr
from sqlalchemy import select
from sqlalchemy.orm import Session

from opentally_core import AppUser, Company, FollowUp, Visit

from ..deps import current_company, current_user, get_db, require
from ..security import hash_password, permissions_for

router = APIRouter()

ROLES = ("owner", "manager", "salesperson", "auditor")


def _minutes_between(start: datetime, end: datetime) -> int:
    """SQLite hands back naive datetimes; treat everything as UTC."""
    if start.tzinfo is None:
        start = start.replace(tzinfo=timezone.utc)
    if end.tzinfo is None:
        end = end.replace(tzinfo=timezone.utc)
    return round((end - start).total_seconds() / 60)


class UserIn(BaseModel):
    email: EmailStr
    name: str = ""
    password: str
    role: str = "salesperson"
    permissions: dict | None = None


class UserPatch(BaseModel):
    name: str | None = None
    role: str | None = None
    is_active: bool | None = None
    password: str | None = None
    permissions: dict | None = None


class CheckInIn(BaseModel):
    party: str
    lat: float | None = None
    lng: float | None = None
    notes: str | None = None


class CheckOutIn(BaseModel):
    notes: str | None = None
    lat: float | None = None
    lng: float | None = None
    photo_url: str | None = None


class FollowUpIn(BaseModel):
    party: str
    due_at: datetime
    note: str | None = None
    assigned_to: int | None = None


# ------------------------------------------------------------------ users

@router.get("/team")
def list_team(
    company: Company = Depends(current_company),
    db: Session = Depends(get_db),
    _=Depends(require("team.view")),
) -> dict:
    rows = db.execute(
        select(AppUser).where((AppUser.company_id == company.id) | (AppUser.role == "owner"))
    ).scalars().all()
    return {
        "users": [
            {
                "id": u.id, "email": u.email, "name": u.name, "role": u.role,
                "is_active": u.is_active, "last_login_at": u.last_login_at.isoformat() if u.last_login_at else None,
                "permissions": permissions_for(u.role, u.permissions),
            }
            for u in rows
        ]
    }


@router.post("/team", status_code=status.HTTP_201_CREATED)
def add_user(
    body: UserIn,
    company: Company = Depends(current_company),
    db: Session = Depends(get_db),
    _=Depends(require("team.view")),
) -> dict:
    if body.role not in ROLES:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, f"role must be one of {ROLES}")
    exists = db.execute(select(AppUser).where(AppUser.email == body.email.lower())).scalar_one_or_none()
    if exists:
        raise HTTPException(status.HTTP_409_CONFLICT, "email already registered")
    if len(body.password) < 8:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "password must be at least 8 characters")
    user = AppUser(
        email=body.email.lower(), name=body.name or body.email.split("@")[0],
        password_hash=hash_password(body.password), role=body.role,
        company_id=company.id, permissions=body.permissions,
    )
    db.add(user)
    db.commit()
    return {"id": user.id, "email": user.email, "role": user.role}


@router.patch("/team/{user_id}")
def patch_user(
    user_id: int,
    body: UserPatch,
    company: Company = Depends(current_company),
    db: Session = Depends(get_db),
    me: AppUser = Depends(current_user),
    _=Depends(require("team.view")),
) -> dict:
    user = db.get(AppUser, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "user not found")
    if user.company_id not in (None, company.id) and me.role != "owner":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "not your team member")
    if body.role and body.role not in ROLES:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, f"role must be one of {ROLES}")
    for field in ("name", "role", "is_active", "permissions"):
        value = getattr(body, field)
        if value is not None:
            setattr(user, field, value)
    if body.password:
        if len(body.password) < 8:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "password too short")
        user.password_hash = hash_password(body.password)
    db.commit()
    return {"id": user.id, "role": user.role, "is_active": user.is_active}


# ------------------------------------------------------------------ visits

@router.post("/visits/checkin", status_code=status.HTTP_201_CREATED)
def check_in(
    body: CheckInIn,
    company: Company = Depends(current_company),
    db: Session = Depends(get_db),
    user: AppUser = Depends(require("visits")),
) -> dict:
    open_visit = db.execute(
        select(Visit).where(
            Visit.company_id == company.id, Visit.user_id == user.id, Visit.check_out_at.is_(None)
        )
    ).scalars().first()
    if open_visit is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, f"already checked in at {open_visit.party_ledger}")
    visit = Visit(
        company_id=company.id, user_id=user.id, party_ledger=body.party,
        lat=body.lat, lng=body.lng, notes=body.notes,
    )
    db.add(visit)
    db.commit()
    return {"id": visit.id, "party": visit.party_ledger, "check_in_at": visit.check_in_at.isoformat()}


@router.post("/visits/{visit_id}/checkout")
def check_out(
    visit_id: int,
    body: CheckOutIn,
    company: Company = Depends(current_company),
    db: Session = Depends(get_db),
    user: AppUser = Depends(require("visits")),
) -> dict:
    visit = db.get(Visit, visit_id)
    if visit is None or visit.company_id != company.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "visit not found")
    if visit.user_id != user.id and user.role not in ("owner", "manager"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "not your visit")
    if visit.check_out_at is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "already checked out")
    visit.check_out_at = datetime.now(timezone.utc)
    visit.notes = body.notes or visit.notes
    visit.lat = body.lat or visit.lat
    visit.lng = body.lng or visit.lng
    visit.photo_url = body.photo_url or visit.photo_url
    db.commit()
    return {"id": visit.id, "minutes_at_customer": _minutes_between(visit.check_in_at, visit.check_out_at)}


@router.get("/visits")
def list_visits(
    from_date: date | None = Query(default=None, alias="from"),
    to_date: date | None = Query(default=None, alias="to"),
    mine: bool = False,
    company: Company = Depends(current_company),
    db: Session = Depends(get_db),
    user: AppUser = Depends(require("visits")),
) -> dict:
    q = select(Visit).where(Visit.company_id == company.id)
    if mine or user.role == "salesperson":
        q = q.where(Visit.user_id == user.id)
    if from_date:
        q = q.where(Visit.check_in_at >= datetime.combine(from_date, datetime.min.time()))
    if to_date:
        q = q.where(Visit.check_in_at <= datetime.combine(to_date, datetime.max.time()))
    rows = db.execute(q.order_by(Visit.check_in_at.desc()).limit(200)).scalars().all()
    return {
        "visits": [
            {
                "id": v.id, "party": v.party_ledger, "user_id": v.user_id,
                "check_in_at": v.check_in_at.isoformat(),
                "check_out_at": v.check_out_at.isoformat() if v.check_out_at else None,
                "minutes": _minutes_between(v.check_in_at, v.check_out_at) if v.check_out_at else None,
                "lat": v.lat, "lng": v.lng, "notes": v.notes,
            }
            for v in rows
        ]
    }


# ------------------------------------------------------------------ follow-ups

@router.post("/followups", status_code=status.HTTP_201_CREATED)
def create_followup(
    body: FollowUpIn,
    company: Company = Depends(current_company),
    db: Session = Depends(get_db),
    user: AppUser = Depends(require("followups")),
) -> dict:
    follow = FollowUp(
        company_id=company.id, assigned_to=body.assigned_to or user.id,
        party_ledger=body.party, due_at=body.due_at, note=body.note,
    )
    db.add(follow)
    db.commit()
    return {"id": follow.id, "due_at": follow.due_at.isoformat()}


@router.get("/followups")
def list_followups(
    status_filter: str | None = Query(default="open", alias="status"),
    company: Company = Depends(current_company),
    db: Session = Depends(get_db),
    user: AppUser = Depends(require("followups")),
) -> dict:
    q = select(FollowUp).where(FollowUp.company_id == company.id)
    if status_filter:
        q = q.where(FollowUp.status == status_filter)
    if user.role == "salesperson":
        q = q.where(FollowUp.assigned_to == user.id)
    rows = db.execute(q.order_by(FollowUp.due_at).limit(200)).scalars().all()
    return {
        "followups": [
            {
                "id": f.id, "party": f.party_ledger, "due_at": f.due_at.isoformat(),
                "note": f.note, "status": f.status, "assigned_to": f.assigned_to,
            }
            for f in rows
        ]
    }


@router.post("/followups/{followup_id}/done")
def complete_followup(
    followup_id: int,
    company: Company = Depends(current_company),
    db: Session = Depends(get_db),
    _=Depends(require("followups")),
) -> dict:
    follow = db.get(FollowUp, followup_id)
    if follow is None or follow.company_id != company.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "follow-up not found")
    follow.status = "done"
    db.commit()
    return {"id": follow.id, "status": follow.status}
