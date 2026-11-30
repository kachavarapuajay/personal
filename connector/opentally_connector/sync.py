"""The sync engine: Tally -> local cache -> backend, and outbox -> Tally."""
from __future__ import annotations

import json
import logging
import time
import uuid
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from opentally_core import Company, OutboxEntry, SyncCursor
from opentally_core.db import init_db, make_engine, make_session_factory
from opentally_core.sync import apply_batch
from opentally_core.utils import fy_start_for
from sqlalchemy import select

from .api_client import BackendClient, BackendError
from .config import ConnectorConfig
from .normalize import (
    max_alter_id,
    parse_groups,
    parse_ledgers,
    parse_stock_groups,
    parse_stock_items,
    parse_vouchers,
)
from .tally_client import TallyClient, TallyError, TallyUnavailable, TallyImportError
from .voucher_import import build_voucher, is_master

log = logging.getLogger(__name__)

ENTITIES = ("ledger_groups", "ledgers", "stock_groups", "stock_items", "vouchers")


@dataclass
class EntityReport:
    entity: str
    fetched: int = 0
    stored: int = 0
    pushed: int = 0
    watermark: int = 0
    duration_ms: int = 0
    error: str | None = None


@dataclass
class SyncReport:
    started_at: str = ""
    finished_at: str = ""
    tally_company: str = ""
    full: bool = False
    entities: list[EntityReport] = field(default_factory=list)
    outbox_imported: int = 0
    outbox_failed: int = 0
    error: str | None = None

    def as_dict(self) -> dict:
        return asdict(self)


class SyncEngine:
    def __init__(
        self,
        config: ConnectorConfig,
        tally: TallyClient | None = None,
        backend: BackendClient | None = None,
        on_event=None,
    ):
        self.config = config
        self.on_event = on_event or (lambda message, **_: None)
        self.tally = tally or TallyClient(config.tally_url, config.tally_timeout, config.tally_company or None)
        self.backend = backend
        if self.backend is None and config.backend_url:
            self.backend = BackendClient(
                config.backend_url, config.company_token, config.verify_tls
            )
        Path(config.data_dir).mkdir(parents=True, exist_ok=True)
        self.engine = make_engine(config.local_db_url)
        init_db(self.engine)
        self.Session = make_session_factory(self.engine)

    # ------------------------------------------------------------------ state
    @property
    def state_path(self) -> Path:
        return Path(self.config.data_dir) / "state.json"

    def read_state(self) -> dict:
        if self.state_path.exists():
            try:
                return json.loads(self.state_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                return {}
        return {}

    def write_state(self, state: dict) -> None:
        self.state_path.write_text(json.dumps(state, indent=2), encoding="utf-8")

    # ------------------------------------------------------------------ company
    def local_company(self, session, meta: dict | None = None) -> Company:
        tally_name = (
            (meta or {}).get("name")
            or self.config.tally_company
            or "Tally Company"
        )
        company_id = self.config.company_id or str(
            uuid.uuid5(uuid.NAMESPACE_URL, f"opentally:{tally_name}")
        ).replace("-", "")[:24]
        company = session.get(Company, company_id)
        if company is None:
            company = Company(
                id=company_id,
                tally_name=tally_name,
                display_name=(meta or {}).get("name") or tally_name,
                gstin=(meta or {}).get("gstin"),
                state=(meta or {}).get("state"),
                sync_mode="cloud" if self.backend else "lan",
            )
            session.add(company)
        else:
            company.tally_name = tally_name
            if meta:
                company.display_name = meta.get("name") or company.display_name
                company.gstin = meta.get("gstin") or company.gstin
                company.state = meta.get("state") or company.state
        company.last_sync_at = datetime.now(timezone.utc)
        session.commit()
        return company

    # ------------------------------------------------------------------ run
    def run(self, full: bool = False) -> SyncReport:
        report = SyncReport(
            started_at=datetime.now(timezone.utc).isoformat(), full=full
        )
        started = time.time()
        session = self.Session()
        try:
            meta = self.tally.fetch_companies_meta()
            if meta is None:
                raise TallyError("No company is open in Tally. Load a company and try again.")
            report.tally_company = meta["name"]
            if not self.config.tally_company:
                self.config.tally_company = meta["name"]
                self.config.save()
            self.tally.company = meta["name"]
            company = self.local_company(session, meta)

            if full:
                for cursor in session.execute(
                    select(SyncCursor).where(SyncCursor.company_id == company.id)
                ).scalars():
                    cursor.watermark = 0
                session.commit()

            today = date.today()
            fy_start = fy_start_for(today)
            window_start = today - timedelta(days=self.config.sync_window_days)

            for entity in ENTITIES:
                entity_started = time.time()
                item = EntityReport(entity=entity)
                try:
                    records, watermark = self._fetch(entity, session, company, fy_start, window_start, today)
                    item.fetched = len(records)
                    item.watermark = watermark
                    if records:
                        stored, _ = apply_batch(
                            session, company, entity, records, watermark=watermark, full=full
                        )
                        session.commit()
                        item.stored = stored
                        item.pushed = self._push(entity, records, watermark, full)
                    else:
                        cursor = self._cursor(session, company.id, entity)
                        cursor.watermark = max(cursor.watermark, watermark)
                        session.commit()
                    self.on_event(f"{entity}: {item.fetched} fetched, {item.pushed} pushed")
                except TallyUnavailable as exc:
                    # One hung request wedges Tally's single-threaded gateway;
                    # hammering it with the remaining entities just wastes
                    # minutes and makes recovery harder.
                    session.rollback()
                    item.error = str(exc)
                    report.error = str(exc)
                    log.warning("sync stopped at %s: %s", entity, exc)
                    if not self.tally.probe():
                        report.error = (
                            f"{exc} Sync stopped at {entity}; the remaining data will be "
                            "picked up next cycle."
                        )
                        log.error("Tally is not answering — stopping this cycle")
                        break
                except (TallyError, BackendError, ValueError) as exc:
                    session.rollback()
                    item.error = str(exc)
                    report.error = str(exc)
                    log.exception("sync failed for %s", entity)
                item.duration_ms = int((time.time() - entity_started) * 1000)
                report.entities.append(item)

            if self.config.import_outbox:
                imported, failed = self.process_outbox(session)
                report.outbox_imported = imported
                report.outbox_failed = failed

            if self.backend:
                try:
                    self.backend.heartbeat(
                        status="ok" if not report.error else "error",
                        tally_reachable=True,
                        message=report.error,
                    )
                except BackendError as exc:  # heartbeat is best effort
                    log.warning("heartbeat failed: %s", exc)
        except TallyError as exc:
            report.error = str(exc)
            self.on_event(f"sync failed: {exc}", level="error")
        finally:
            session.close()
            report.finished_at = datetime.now(timezone.utc).isoformat()
            state = self.read_state()
            state.update(
                {
                    "last_sync_at": report.finished_at,
                    "last_sync_ok": report.error is None,
                    "last_error": report.error,
                    "last_duration_s": round(time.time() - started, 1),
                    "last_counts": {e.entity: e.pushed for e in report.entities},
                    "tally_company": report.tally_company,
                }
            )
            self.write_state(state)
        return report

    # ------------------------------------------------------------------ helpers
    def _cursor(self, session, company_id: str, entity: str) -> SyncCursor:
        cursor = session.execute(
            select(SyncCursor).where(
                SyncCursor.company_id == company_id, SyncCursor.entity == entity
            )
        ).scalar_one_or_none()
        if cursor is None:
            cursor = SyncCursor(company_id=company_id, entity=entity, watermark=0)
            session.add(cursor)
            session.flush()
        return cursor

    def _fetch(self, entity: str, session, company: Company, fy_start, window_start, today):
        watermark = self._cursor(session, company.id, entity).watermark
        if entity == "ledger_groups":
            records = parse_groups(self.tally.fetch_ledger_groups())
            return records, watermark
        if entity == "ledgers":
            root = self.tally.fetch_ledgers(fy_start, today, watermark)
            records = parse_ledgers(root)
            return records, max(watermark, max_alter_id(records))
        if entity == "stock_groups":
            records = parse_stock_groups(self.tally.fetch_stock_groups())
            return records, watermark
        if entity == "stock_items":
            root = self.tally.fetch_stock_items(fy_start, today, watermark)
            records = parse_stock_items(root)
            return records, max(watermark, max_alter_id(records))
        if entity == "vouchers":
            root = self.tally.fetch_vouchers(window_start, today, watermark)
            records = parse_vouchers(root)
            return records, max(watermark, max_alter_id(records))
        raise ValueError(f"unknown entity {entity}")

    def _push(self, entity: str, records: list[dict], watermark: int, full: bool) -> int:
        if not self.backend or not self.config.company_token:
            return 0
        pushed = 0
        batch_size = max(50, self.config.batch_size)
        for start in range(0, len(records), batch_size):
            chunk = records[start : start + batch_size]
            self.backend.push(entity, chunk, watermark, full=full and start == 0)
            pushed += len(chunk)
        return pushed

    # ------------------------------------------------------------------ outbox
    def process_outbox(self, session=None) -> tuple[int, int]:
        """Import vouchers created on the phone into Tally."""
        own_session = session is None
        session = session or self.Session()
        imported = failed = 0
        try:
            entries = self._pending_entries(session)
            for entry in entries:
                try:
                    xml = build_voucher(entry["kind"], entry["payload"], self.tally.company)
                    result = (
                        self.tally.import_master_xml(xml)
                        if is_master(entry["kind"])
                        else self.tally.import_voucher_xml(xml)
                    )
                    voucher_no = entry["payload"].get("number") or str(result.get("last_voucher_id") or "")
                    self._mark(session, entry, "imported", voucher_no, None)
                    imported += 1
                    self.on_event(f"imported {entry['kind']} #{entry['id']} into Tally")
                except (TallyImportError, TallyError, ValueError) as exc:
                    self._mark(session, entry, "failed", None, str(exc))
                    failed += 1
                    self.on_event(f"import failed for #{entry['id']}: {exc}", level="error")
        finally:
            if own_session:
                session.close()
        return imported, failed

    def _pending_entries(self, session) -> list[dict]:
        if self.backend and self.config.company_token:
            return [
                {"id": e["id"], "kind": e["kind"], "payload": e["payload"], "source": "backend"}
                for e in self.backend.pending_outbox()
            ]
        rows = session.execute(
            select(OutboxEntry)
            .where(OutboxEntry.status.in_(("pending", "sent")))
            .order_by(OutboxEntry.id)
            .limit(20)
        ).scalars().all()
        return [
            {"id": r.id, "kind": r.kind, "payload": r.payload, "source": "local"} for r in rows
        ]

    def _mark(self, session, entry: dict, status: str, voucher_no: str | None, error: str | None):
        if entry.get("source") == "backend" and self.backend:
            self.backend.outbox_result(entry["id"], status, voucher_no, error)
            return
        row = session.get(OutboxEntry, entry["id"])
        if row is None:
            return
        row.status = status
        row.tally_voucher_number = voucher_no
        row.error = error
        row.processed_at = datetime.now(timezone.utc)
        session.commit()
