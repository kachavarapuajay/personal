from __future__ import annotations

import jwt
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr
from sqlalchemy import select
from sqlalchemy.orm import Session

from opentally_core import AppUser, Company, Device

from ..deps import current_user, get_db
from ..security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    permissions_for,
    verify_password,
)

router = APIRouter()


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class RefreshIn(BaseModel):
    refresh_token: str


class ChangePasswordIn(BaseModel):
    current_password: str
    new_password: str


class DeviceIn(BaseModel):
    name: str = "Android phone"
    platform: str = "android"
    push_token: str | None = None


def _user_payload(user: AppUser) -> dict:
    return {
        "id": user.id,
        "email": user.email,
        "name": user.name,
        "role": user.role,
        "company_id": user.company_id,
        "permissions": permissions_for(user.role, user.permissions),
    }


@router.post("/login")
def login(body: LoginIn, db: Session = Depends(get_db)) -> dict:
    user = db.execute(select(AppUser).where(AppUser.email == body.email.lower())).scalar_one_or_none()
    if user is None or not verify_password(body.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid email or password")
    if not user.is_active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "account disabled")
    from datetime import datetime, timezone

    user.last_login_at = datetime.now(timezone.utc)
    db.commit()
    return {
        "access_token": create_access_token(user.id, user.role, user.company_id),
        "refresh_token": create_refresh_token(user.id),
        "token_type": "bearer",
        "user": _user_payload(user),
    }


@router.post("/refresh")
def refresh(body: RefreshIn, db: Session = Depends(get_db)) -> dict:
    try:
        payload = decode_token(body.refresh_token)
    except jwt.PyJWTError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid refresh token")
    if payload.get("typ") != "refresh":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "wrong token type")
    user = db.get(AppUser, int(payload["sub"]))
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "user disabled")
    return {
        "access_token": create_access_token(user.id, user.role, user.company_id),
        "refresh_token": create_refresh_token(user.id),
        "token_type": "bearer",
    }


@router.get("/me")
def me(user: AppUser = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    company = db.get(Company, user.company_id) if user.company_id else None
    return {
        "user": _user_payload(user),
        "company": (
            {
                "id": company.id,
                "name": company.display_name or company.tally_name,
                "gstin": company.gstin,
                "last_sync_at": company.last_sync_at.isoformat() if company.last_sync_at else None,
            }
            if company
            else None
        ),
    }


@router.post("/change-password")
def change_password(
    body: ChangePasswordIn, user: AppUser = Depends(current_user), db: Session = Depends(get_db)
) -> dict:
    if not verify_password(body.current_password, user.password_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "current password is wrong")
    if len(body.new_password) < 8:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "password must be at least 8 characters")
    user.password_hash = hash_password(body.new_password)
    db.commit()
    return {"status": "password changed"}


@router.post("/devices")
def register_device(
    body: DeviceIn, user: AppUser = Depends(current_user), db: Session = Depends(get_db)
) -> dict:
    device = Device(user_id=user.id, name=body.name, platform=body.platform, push_token=body.push_token)
    db.add(device)
    db.commit()
    return {"id": device.id, "name": device.name}
