from __future__ import annotations

from datetime import date

import jwt
from fastapi import Depends, Header, HTTPException, Query, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from opentally_core import AppUser, Company
from opentally_core.db import make_engine, make_session_factory

from .config import settings
from .security import decode_token, has_permission, token_hash

engine = make_engine(settings.database_url)
SessionLocal = make_session_factory(engine)

bearer = HTTPBearer(auto_error=False)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _user_from_token(token: str, db: Session) -> AppUser:
    try:
        payload = decode_token(token)
    except jwt.ExpiredSignatureError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "token expired")
    except jwt.PyJWTError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid token")
    if payload.get("typ") != "access":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "wrong token type")
    user = db.get(AppUser, int(payload["sub"]))
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "user disabled")
    return user


def current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> AppUser:
    if creds is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "missing bearer token")
    return _user_from_token(creds.credentials, db)


def require(permission: str):
    def _dep(user: AppUser = Depends(current_user)) -> AppUser:
        if not has_permission(user.role, user.permissions, permission):
            raise HTTPException(status.HTTP_403_FORBIDDEN, f"missing permission: {permission}")
        return user

    return _dep


def current_company(
    user: AppUser = Depends(current_user),
    db: Session = Depends(get_db),
    company_id: str | None = Query(default=None, description="Only needed for multi-company owners"),
) -> Company:
    target = company_id or user.company_id
    if target is None:
        first = (
            db.execute(
                select(Company)
                .where(Company.is_active.is_(True))
                .order_by(Company.created_at, Company.id)
            )
            .scalars()
            .first()
        )
        if first is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "no company registered yet")
        return first
    company = db.get(Company, target)
    if company is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "company not found")
    if user.role != "owner" and user.company_id != company.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "not your company")
    return company


def connector_company(
    db: Session = Depends(get_db),
    x_company_token: str | None = Header(default=None, alias="X-Company-Token"),
) -> Company:
    """The Windows connector authenticates with a per-company token."""
    if not x_company_token:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "missing X-Company-Token")
    company = db.execute(
        select(Company).where(Company.token_hash == token_hash(x_company_token))
    ).scalar_one_or_none()
    if company is None or not company.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid company token")
    return company


class DateRange:
    """Default window: financial year to date."""

    def __init__(
        self,
        from_date: date | None = Query(default=None, alias="from"),
        to_date: date | None = Query(default=None, alias="to"),
    ):
        today = date.today()
        fy_start = date(today.year if today.month >= 4 else today.year - 1, 4, 1)
        self.start = from_date or fy_start
        self.end = to_date or today
        if self.start > self.end:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "from must be before to")
