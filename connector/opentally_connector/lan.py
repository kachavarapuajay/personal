"""LAN mode: the phone talks straight to this PC over Wi-Fi, no cloud needed.

The routes mirror the backend's `/api/v1/*` so the Android app only has to change
its base URL, and authentication is the connector's LAN PIN.
"""
from __future__ import annotations

import hmac
from datetime import date, datetime, timezone

from fastapi import Depends, FastAPI, Header, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy import select

from opentally_core import Company, FollowUp, Ledger, OutboxEntry, Reminder, Visit
from opentally_core import analytics as A
from opentally_core.reminders import build_message, share_links

from . import __version__
from .config import ConnectorConfig

router_prefix = "/api/v1"


class DateRange:
    def __init__(
        self,
        from_date: date | None = Query(default=None, alias="from"),
        to_date: date | None = Query(default=None, alias="to"),
    ):
        today = date.today()
        self.start = from_date or date(today.year if today.month >= 4 else today.year - 1, 4, 1)
        self.end = to_date or today
        if self.start > self.end:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "from must be before to")


class PinIn(BaseModel):
    pin: str


class EntryIn(BaseModel):
    kind: str
    payload: dict
    client_id: str | None = None


class ReminderIn(BaseModel):
    party: str
    channel: str = "whatsapp"
    message: str | None = None
    include_bills: bool = True
    bank_details: str | None = None


class CheckInIn(BaseModel):
    party: str
    lat: float | None = None
    lng: float | None = None
    notes: str | None = None


class CheckOutIn(BaseModel):
    notes: str | None = None
    lat: float | None = None
    lng: float | None = None


class FollowUpIn(BaseModel):
    party: str
    due_at: datetime
    note: str | None = None


def create_lan_app(config: ConnectorConfig, session_factory) -> FastAPI:
    app = FastAPI(title="OpenTally Connector (LAN)", version=__version__)
    app.add_middleware(
        CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
    )

    def db():
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    def auth(
        authorization: str | None = Header(default=None),
        x_lan_pin: str | None = Header(default=None),
    ) -> str:
        token = x_lan_pin or ""
        if authorization and authorization.lower().startswith("bearer "):
            token = authorization[7:].strip()
        if not token or not hmac.compare_digest(token, config.lan_pin):
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "wrong LAN PIN")
        return token

    def company(session=Depends(db)) -> Company:
        first = session.execute(select(Company).order_by(Company.created_at)).scalars().first()
        if first is None:
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "no data synced yet")
        return first

    # ------------------------------------------------------------- meta
    @app.get("/lan/ping")
    def ping() -> dict:
        return {
            "app": "OpenTally Connector",
            "version": __version__,
            "mode": "lan",
            "tally_url": config.tally_url,
            "company": config.tally_company,
            "time": datetime.now().isoformat(),
        }

    @app.post(f"{router_prefix}/auth/login")
    def lan_login(body: PinIn) -> dict:
        if not hmac.compare_digest(body.pin, config.lan_pin):
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "wrong LAN PIN")
        with session_factory() as session:
            first = session.execute(select(Company).order_by(Company.created_at)).scalars().first()
        return {
            "access_token": body.pin,
            "refresh_token": body.pin,
            "token_type": "bearer",
            "user": {
                "id": 0,
                "email": "lan@local",
                "name": "LAN user",
                "role": "owner",
                "company_id": first.id if first else None,
                "permissions": ["*"],
            },
            "company": {
                "id": first.id if first else None,
                "name": (first.display_name or first.tally_name) if first else None,
            },
        }

    @app.get(f"{router_prefix}/bootstrap")
    def bootstrap(session=Depends(db), _=Depends(auth)) -> dict:
        first = company(session)
        return {
            "company": {
                "id": first.id,
                "name": first.display_name or first.tally_name,
                "tally_name": first.tally_name,
                "gstin": first.gstin,
                "state": first.state,
                "sync_mode": "lan",
                "last_sync_at": first.last_sync_at.isoformat() if first.last_sync_at else None,
                "last_sync_status": first.last_sync_status,
            },
            "user": {"id": 0, "name": "LAN user", "role": "owner", "permissions": ["*"]},
            "counts": {"stock_items": 0, "pending_entries": 0},
            "currency": first.currency or "INR",
        }

    @app.get(f"{router_prefix}/dashboard")
    def dashboard(rng: DateRange = Depends(), session=Depends(db), _=Depends(auth)) -> dict:
        first = company(session)
        return A.dashboard(session, first.id, rng.start, rng.end)

    @app.get(f"{router_prefix}/outstanding")
    def outstanding(
        side: str = Query(default="receivable", pattern="^(receivable|payable)$"),
        as_on: date | None = None,
        search: str | None = None,
        session=Depends(db),
        _=Depends(auth),
    ) -> dict:
        first = company(session)
        return A.outstanding(session, first.id, as_on or date.today(), side, search=search)

    @app.get(f"{router_prefix}/parties")
    def parties(
        side: str | None = None,
        search: str | None = None,
        limit: int = 100,
        session=Depends(db),
        _=Depends(auth),
    ) -> dict:
        first = company(session)
        return {"parties": A.parties(session, first.id, side, search, limit)}

    @app.get(f"{router_prefix}/parties/{{party}}")
    def party(party: str, as_on: date | None = None, session=Depends(db), _=Depends(auth)) -> dict:
        first = company(session)
        try:
            return A.party_360(session, first.id, party, as_on)
        except A.NotFound as exc:
            raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc))

    @app.get(f"{router_prefix}/ledger/{{ledger}}")
    def ledger(ledger: str, rng: DateRange = Depends(), session=Depends(db), _=Depends(auth)) -> dict:
        first = company(session)
        try:
            return A.ledger_report(session, first.id, ledger, rng.start, rng.end)
        except A.NotFound as exc:
            raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc))

    @app.get(f"{router_prefix}/analysis")
    def analysis(
        kind: str = "sales",
        group_by: str = "customer",
        rng: DateRange = Depends(),
        limit: int = 50,
        session=Depends(db),
        _=Depends(auth),
    ) -> dict:
        first = company(session)
        return A.analysis(session, first.id, rng.start, rng.end, kind, group_by, limit)

    @app.get(f"{router_prefix}/gst")
    def gst(rng: DateRange = Depends(), session=Depends(db), _=Depends(auth)) -> dict:
        first = company(session)
        return A.gst_summary(session, first.id, rng.start, rng.end)

    @app.get(f"{router_prefix}/stock")
    def stock(low_only: bool = False, session=Depends(db), _=Depends(auth)) -> dict:
        first = company(session)
        return A.stock_summary(session, first.id, low_only)

    @app.get(f"{router_prefix}/stock/movement")
    def stock_movement(days: int = 30, session=Depends(db), _=Depends(auth)) -> dict:
        first = company(session)
        return A.stock_movement(session, first.id, days)

    @app.get(f"{router_prefix}/daybook")
    def daybook(
        rng: DateRange = Depends(),
        types: str | None = None,
        session=Depends(db),
        _=Depends(auth),
    ) -> dict:
        first = company(session)
        type_list = [t.strip() for t in types.split(",")] if types else None
        return A.daybook(session, first.id, rng.start, rng.end, type_list)

    @app.get(f"{router_prefix}/vouchers/{{voucher_id}}")
    def voucher(voucher_id: int, session=Depends(db), _=Depends(auth)) -> dict:
        first = company(session)
        try:
            return A.voucher_detail(session, first.id, voucher_id)
        except A.NotFound as exc:
            raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc))

    @app.get(f"{router_prefix}/orders/pending")
    def orders_pending(session=Depends(db), _=Depends(auth)) -> dict:
        first = company(session)
        return A.orders_pending(session, first.id)

    @app.get(f"{router_prefix}/cash-bank")
    def cash_bank(session=Depends(db), _=Depends(auth)) -> dict:
        first = company(session)
        return A.cash_bank(session, first.id)

    @app.get(f"{router_prefix}/inactive/customers")
    def inactive_customers(days: int = 60, session=Depends(db), _=Depends(auth)) -> dict:
        first = company(session)
        return A.inactive_parties(session, first.id, days)

    @app.get(f"{router_prefix}/inactive/items")
    def inactive_items(days: int = 30, session=Depends(db), _=Depends(auth)) -> dict:
        first = company(session)
        return A.inactive_items(session, first.id, days)

    @app.get(f"{router_prefix}/expenses")
    def expenses(rng: DateRange = Depends(), session=Depends(db), _=Depends(auth)) -> dict:
        first = company(session)
        return A.expense_analysis(session, first.id, rng.start, rng.end)

    # ------------------------------------------------------------- entries
    @app.post(f"{router_prefix}/entries", status_code=status.HTTP_201_CREATED)
    def create_entry(body: EntryIn, session=Depends(db), _=Depends(auth)) -> dict:
        if body.kind not in (
            "sales_order", "sales_invoice", "purchase_order", "purchase_invoice",
            "receipt", "payment", "journal", "delivery_note", "receipt_note",
            "ledger_create", "item_create",
        ):
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "unsupported entry kind")
        payload = dict(body.payload)
        if body.kind in ("sales_order", "sales_invoice", "purchase_order", "purchase_invoice",
                         "delivery_note", "receipt_note", "receipt", "payment") and not payload.get("party"):
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "party is required")
        payload.setdefault("date", date.today().isoformat())
        payload["created_on_device"] = True
        first = company(session)

        # A retried offline entry must not become a second voucher in Tally.
        if body.client_id:
            existing = session.execute(
                select(OutboxEntry).where(
                    OutboxEntry.company_id == first.id,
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

        entry = OutboxEntry(
            company_id=first.id, kind=body.kind, payload=payload, status="pending",
            client_id=body.client_id,
        )
        session.add(entry)
        session.commit()
        return {
            "id": entry.id,
            "kind": entry.kind,
            "status": entry.status,
            "message": "Queued. The connector will import it into Tally on the next cycle.",
        }

    @app.get(f"{router_prefix}/entries")
    def list_entries(limit: int = 50, session=Depends(db), _=Depends(auth)) -> dict:
        first = company(session)
        rows = session.execute(
            select(OutboxEntry)
            .where(OutboxEntry.company_id == first.id)
            .order_by(OutboxEntry.id.desc())
            .limit(limit)
        ).scalars().all()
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


    # ------------------------------------------------------------- reminders
    @app.post(f"{router_prefix}/reminders", status_code=status.HTTP_201_CREATED)
    def create_reminder(body: ReminderIn, session=Depends(db), _=Depends(auth)) -> dict:
        if body.channel not in ("whatsapp", "email", "sms"):
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY,
                                "channel must be whatsapp, email or sms")
        first = company(session)
        party = session.execute(
            select(Ledger).where(Ledger.company_id == first.id, Ledger.name == body.party)
        ).scalar_one_or_none()
        if party is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "party not found")

        as_on = date.today()
        ageing = A.outstanding(session, first.id, as_on, "receivable")
        mine = next((p for p in ageing["parties"] if p["party"] == party.name), None)
        amount = mine["amount"] if mine else abs(float(party.closing_balance or 0))
        bills = mine["bills"] if mine else []
        text = body.message or build_message(
            company_name=first.display_name or first.tally_name,
            party_name=party.name,
            amount=amount,
            as_on=as_on,
            bills=bills,
            include_bills=body.include_bills,
            bank_details=body.bank_details,
        )
        reminder = Reminder(
            company_id=first.id, party_ledger=party.name, channel=body.channel,
            message=text, amount=amount, bills=bills, status="draft",
        )
        session.add(reminder)
        session.commit()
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

    @app.get(f"{router_prefix}/reminders")
    def list_reminders(limit: int = 100, session=Depends(db), _=Depends(auth)) -> dict:
        first = company(session)
        rows = session.execute(
            select(Reminder).where(Reminder.company_id == first.id)
            .order_by(Reminder.id.desc()).limit(limit)
        ).scalars().all()
        return {"reminders": [
            {"id": r.id, "party": r.party_ledger, "channel": r.channel,
             "amount": float(r.amount), "status": r.status,
             "created_at": r.created_at.isoformat(),
             "sent_at": r.sent_at.isoformat() if r.sent_at else None,
             "message": r.message}
            for r in rows
        ]}

    # ------------------------------------------------------------- visits
    @app.post(f"{router_prefix}/visits/checkin", status_code=status.HTTP_201_CREATED)
    def check_in(body: CheckInIn, session=Depends(db), _=Depends(auth)) -> dict:
        first = company(session)
        open_visit = session.execute(
            select(Visit).where(Visit.company_id == first.id, Visit.check_out_at.is_(None))
        ).scalars().first()
        if open_visit is not None:
            raise HTTPException(status.HTTP_409_CONFLICT,
                                f"already checked in at {open_visit.party_ledger}")
        visit = Visit(company_id=first.id, party_ledger=body.party,
                      lat=body.lat, lng=body.lng, notes=body.notes)
        session.add(visit)
        session.commit()
        return {"id": visit.id, "party": visit.party_ledger,
                "check_in_at": visit.check_in_at.isoformat()}

    @app.post(f"{router_prefix}/visits/{{visit_id}}/checkout")
    def check_out(visit_id: int, body: CheckOutIn, session=Depends(db), _=Depends(auth)) -> dict:
        first = company(session)
        visit = session.get(Visit, visit_id)
        if visit is None or visit.company_id != first.id:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "visit not found")
        if visit.check_out_at is not None:
            raise HTTPException(status.HTTP_409_CONFLICT, "already checked out")
        visit.check_out_at = datetime.now(timezone.utc)
        visit.notes = body.notes or visit.notes
        visit.lat = body.lat or visit.lat
        visit.lng = body.lng or visit.lng
        session.commit()
        start, end = visit.check_in_at, visit.check_out_at
        if start.tzinfo is None:
            start = start.replace(tzinfo=timezone.utc)
        if end.tzinfo is None:
            end = end.replace(tzinfo=timezone.utc)
        return {"id": visit.id, "minutes_at_customer": round((end - start).total_seconds() / 60)}

    @app.get(f"{router_prefix}/visits")
    def list_visits(limit: int = 200, session=Depends(db), _=Depends(auth)) -> dict:
        first = company(session)
        rows = session.execute(
            select(Visit).where(Visit.company_id == first.id)
            .order_by(Visit.check_in_at.desc()).limit(limit)
        ).scalars().all()
        out = []
        for v in rows:
            minutes = None
            if v.check_out_at:
                start, end = v.check_in_at, v.check_out_at
                if start.tzinfo is None:
                    start = start.replace(tzinfo=timezone.utc)
                if end.tzinfo is None:
                    end = end.replace(tzinfo=timezone.utc)
                minutes = round((end - start).total_seconds() / 60)
            out.append({
                "id": v.id, "party": v.party_ledger,
                "check_in_at": v.check_in_at.isoformat(),
                "check_out_at": v.check_out_at.isoformat() if v.check_out_at else None,
                "minutes": minutes, "lat": v.lat, "lng": v.lng, "notes": v.notes,
            })
        return {"visits": out}

    # ------------------------------------------------------------- follow-ups
    @app.post(f"{router_prefix}/followups", status_code=status.HTTP_201_CREATED)
    def create_followup(body: FollowUpIn, session=Depends(db), _=Depends(auth)) -> dict:
        first = company(session)
        follow = FollowUp(company_id=first.id, party_ledger=body.party,
                          due_at=body.due_at, note=body.note)
        session.add(follow)
        session.commit()
        return {"id": follow.id, "due_at": follow.due_at.isoformat()}

    @app.get(f"{router_prefix}/followups")
    def list_followups(status_filter: str | None = Query(default="open", alias="status"),
                       session=Depends(db), _=Depends(auth)) -> dict:
        first = company(session)
        q = select(FollowUp).where(FollowUp.company_id == first.id)
        if status_filter:
            q = q.where(FollowUp.status == status_filter)
        rows = session.execute(q.order_by(FollowUp.due_at).limit(200)).scalars().all()
        return {"followups": [
            {"id": f.id, "party": f.party_ledger, "due_at": f.due_at.isoformat(),
             "note": f.note, "status": f.status, "assigned_to": f.assigned_to}
            for f in rows
        ]}

    @app.post(f"{router_prefix}/followups/{{followup_id}}/done")
    def complete_followup(followup_id: int, session=Depends(db), _=Depends(auth)) -> dict:
        first = company(session)
        follow = session.get(FollowUp, followup_id)
        if follow is None or follow.company_id != first.id:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "follow-up not found")
        follow.status = "done"
        session.commit()
        return {"id": follow.id, "status": follow.status}

    return app
