from __future__ import annotations

import logging
from datetime import datetime, timezone

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select

from opentally_core import AppUser
from opentally_core.db import init_db

from .config import settings
from .deps import SessionLocal, engine
from .routers import admin, auth, entries, reminders, reports, sync, team
from .security import hash_password

log = logging.getLogger("opentally")

DESCRIPTION = """
Self-hosted backend for **OpenTally** — an open-source Tally Prime companion for Android and Windows.

* `connector/*` — the Windows agent pushes Tally data here with a per-company token.
* `api/v1/*` — the Android app reads reports and writes vouchers back through the outbox.
"""


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db(engine)
    seed_admin()
    yield


def create_app() -> FastAPI:
    app = FastAPI(title="OpenTally API", version="0.1.0", description=DESCRIPTION, lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(auth.router, prefix="/api/v1/auth", tags=["auth"])
    app.include_router(reports.router, prefix="/api/v1", tags=["reports"])
    app.include_router(entries.router, prefix="/api/v1", tags=["entries"])
    app.include_router(reminders.router, prefix="/api/v1", tags=["reminders"])
    app.include_router(team.router, prefix="/api/v1", tags=["team"])
    app.include_router(admin.router, prefix="/api/v1/admin", tags=["admin"])
    app.include_router(sync.router, prefix="/connector", tags=["connector"])

    @app.get("/health", tags=["meta"])
    def health() -> dict:
        return {
            "status": "ok",
            "app": settings.app_name,
            "version": "0.1.0",
            "time": datetime.now(timezone.utc).isoformat(),
        }

    return app


def seed_admin() -> None:
    with SessionLocal() as db:
        existing = db.execute(select(AppUser)).scalars().first()
        if existing is not None:
            return
        admin = AppUser(
            email=settings.admin_email,
            name="Administrator",
            password_hash=hash_password(settings.admin_password),
            role="owner",
        )
        db.add(admin)
        db.commit()
        log.warning("Created bootstrap admin %s — change the password immediately", settings.admin_email)


app = create_app()
