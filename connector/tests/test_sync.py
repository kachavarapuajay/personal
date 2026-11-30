from datetime import date

from opentally_core import BillAllocation, Ledger, OutboxEntry, SyncCursor, Voucher
from opentally_core import analytics as A
from opentally_connector.sync import SyncEngine
from opentally_connector.tally_client import TallyError, TallyImportError
from sqlalchemy import func, select


def make_engine(config, fake_tally, fake_backend=None):
    return SyncEngine(config, tally=fake_tally, backend=fake_backend)


def test_full_sync_pushes_every_entity(config, fake_tally, fake_backend):
    engine = make_engine(config, fake_tally, fake_backend)
    report = engine.run()

    assert report.error is None, report.error
    pushed = {entity: count for entity, count, _ in fake_backend.pushes}
    assert pushed == {"ledger_groups": 3, "ledgers": 3, "stock_groups": 1, "stock_items": 1, "vouchers": 3}
    assert report.outbox_imported == 0


def test_sync_writes_local_cache(config, fake_tally, fake_backend):
    engine = make_engine(config, fake_tally, fake_backend)
    engine.run()

    with engine.Session() as session:
        assert session.execute(select(func.count()).select_from(Ledger)).scalar_one() == 3
        assert session.execute(select(func.count()).select_from(Voucher)).scalar_one() == 3
        assert session.execute(select(func.count()).select_from(BillAllocation)).scalar_one() == 2
        cursor = session.execute(
            select(SyncCursor).where(SyncCursor.entity == "vouchers")
        ).scalar_one()
        assert cursor.watermark == 56

        dash = A.dashboard(session, cursor.company_id, date(2025, 4, 1), date(2025, 11, 25))
        assert dash["sales"] == 63000.0
        assert dash["receivable"] == 43000.0

        recv = A.outstanding(session, cursor.company_id, date(2025, 11, 25), "receivable")
        ramesh = next(p for p in recv["parties"] if p["party"] == "Ramesh Traders")
        assert ramesh["amount"] == 25000.0
        assert ramesh["bills"][0]["bill"] == "INV-1"


def test_second_run_sends_watermark(config, fake_tally, fake_backend):
    engine = make_engine(config, fake_tally, fake_backend)
    engine.run()
    fake_tally.alter_filters.clear()
    engine.run()
    assert 56 in fake_tally.alter_filters


def test_state_file_written(config, fake_tally, fake_backend):
    engine = make_engine(config, fake_tally, fake_backend)
    engine.run()
    state = engine.read_state()
    assert state["last_sync_ok"] is True
    assert state["tally_company"] == "Acme Traders"


def test_sync_survives_tally_outage(config, fake_tally, fake_backend):
    def boom(*_args, **_kwargs):
        raise TallyError("Tally is closed")

    fake_tally.fetch_companies_meta = boom
    engine = make_engine(config, fake_tally, fake_backend)
    report = engine.run()
    assert report.error and "Tally is closed" in report.error
    assert engine.read_state()["last_sync_ok"] is False


def test_outbox_import_success(config, fake_tally, fake_backend):
    fake_backend.entries = [{
        "id": 7,
        "kind": "sales_invoice",
        "payload": {"party": "Ramesh Traders", "date": "2025-11-25",
                    "items": [{"item": "A4 Paper Ream", "qty": 2, "rate": 410}],
                    "number": "INV-77"},
    }]
    engine = make_engine(config, fake_tally, fake_backend)
    imported, failed = engine.process_outbox()

    assert (imported, failed) == (1, 0)
    assert "INV-77" in fake_tally.imported[0]
    assert fake_backend.results == [(7, "imported")]


def test_outbox_import_failure_is_reported(config, fake_tally, fake_backend):
    fake_backend.entries = [{
        "id": 8, "kind": "receipt",
        "payload": {"party": "Ghost Ledger", "amount": 500},
    }]
    fake_tally.import_error = TallyImportError("Ledger 'Ghost Ledger' does not exist")
    engine = make_engine(config, fake_tally, fake_backend)

    imported, failed = engine.process_outbox()
    assert (imported, failed) == (0, 1)
    assert fake_backend.results == [(8, "failed")]


def test_local_outbox_import_without_backend(config, fake_tally):
    config.backend_url = ""  # LAN-only install
    engine = SyncEngine(config, tally=fake_tally)
    engine.run()
    with engine.Session() as session:
        company = session.execute(select(SyncCursor)).scalars().first()
        session.add(OutboxEntry(
            company_id=company.company_id, kind="ledger_create",
            payload={"name": "New Customer", "parent": "Sundry Debtors"}, status="pending",
        ))
        session.commit()

    imported, failed = engine.process_outbox()
    assert (imported, failed) == (1, 0)
    with engine.Session() as session:
        entry = session.execute(select(OutboxEntry)).scalars().first()
        assert entry.status == "imported"
