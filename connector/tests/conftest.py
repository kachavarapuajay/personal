import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from opentally_connector.config import ConnectorConfig
from opentally_connector.tally_client import TallyImportError

FIXTURES = Path(__file__).parent / "fixtures"


def fixture_xml(name: str) -> ET.Element:
    return ET.fromstring((FIXTURES / name).read_text())


class FakeTally:
    """Stands in for Tally Prime: serves fixtures, records imports."""

    def __init__(self):
        self.company = "Acme Traders"
        self.imported: list[str] = []
        self.import_error: Exception | None = None
        self.alter_filters: list[int] = []

    def fetch_companies_meta(self):
        return {"name": "Acme Traders", "gstin": "27AABCU9603R1ZM", "state": "Maharashtra",
                "books_from": "20250401"}

    def list_companies(self):
        return [self.fetch_companies_meta()]

    def test_connection(self):
        return {"reachable": True, "companies": ["Acme Traders"]}

    def fetch_ledger_groups(self):
        return fixture_xml("groups.xml")

    def fetch_ledgers(self, dfrom, dto, alter_id_gt=0):
        self.alter_filters.append(alter_id_gt)
        return fixture_xml("ledgers.xml")

    def fetch_stock_groups(self):
        return fixture_xml("stock.xml")

    def fetch_stock_items(self, dfrom, dto, alter_id_gt=0):
        return fixture_xml("stock.xml")

    def fetch_vouchers(self, dfrom, dto, alter_id_gt=0):
        self.alter_filters.append(alter_id_gt)
        return fixture_xml("vouchers.xml")

    def import_voucher_xml(self, xml):
        if self.import_error:
            raise self.import_error
        self.imported.append(xml)
        return {"created": 1, "altered": 0, "exceptions": 0, "errors": [], "last_voucher_id": "42"}

    def import_master_xml(self, xml):
        if self.import_error:
            raise self.import_error
        self.imported.append(xml)
        return {"created": 1, "altered": 0, "exceptions": 0, "errors": [], "last_master_id": "9"}


class FakeBackend:
    def __init__(self):
        self.pushes: list[tuple[str, int, int]] = []
        self.entries: list[dict] = []
        self.results: list[tuple[int, str]] = []
        self.heartbeats: list[dict] = []

    def push(self, entity, records, watermark, full=False):
        self.pushes.append((entity, len(records), watermark))
        return {"accepted": len(records)}

    def pending_outbox(self, limit=10):
        return self.entries

    def outbox_result(self, entry_id, status, voucher_number=None, error=None):
        self.results.append((entry_id, status))
        return {"id": entry_id, "status": status}

    def heartbeat(self, status="ok", tally_reachable=True, message=None):
        self.heartbeats.append({"status": status, "message": message})
        return {"ok": True}


@pytest.fixture
def config(tmp_path):
    cfg = ConnectorConfig()
    cfg.data_dir = str(tmp_path / "opentally")
    cfg.tally_company = "Acme Traders"
    cfg.company_token = "test-token"
    cfg.backend_url = "http://backend.test"
    cfg.lan_pin = "4321"
    cfg.sync_window_days = 400
    return cfg


@pytest.fixture
def fake_tally():
    return FakeTally()


@pytest.fixture
def fake_backend():
    return FakeBackend()
