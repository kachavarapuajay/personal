"""Real-world Tally behaviour: it answers with a status page instead of data."""
from datetime import date

import pytest

from opentally_connector.tally_client import TallyClient, TallyError

GATEWAY_PAGE = (
    "<RESPONSE>License server is Running\n\nGateway Version :11.0\n"
    "Gateway Release :2.1.0 (19187)\n\nProduct :TallyPrime\nSerial number :123456</RESPONSE>"
)


def _fake_post(text, status=200):
    class FakeResponse:
        status_code = status

        @property
        def text(self):
            return text

    return lambda *a, **k: FakeResponse()


def test_gateway_status_page_is_reported_clearly(monkeypatch):
    monkeypatch.setattr("opentally_connector.tally_client.requests.post",
                        _fake_post(GATEWAY_PAGE))
    with pytest.raises(TallyError) as exc:
        TallyClient("http://127.0.0.1:9000").post("<ENVELOPE/>")
    message = str(exc.value)
    assert "gateway is running" in message
    assert "acts as Server" in message          # tells the user what to do
    assert "TallyPrime" in message              # includes what Tally said


def test_non_xml_answer_is_reported(monkeypatch):
    monkeypatch.setattr("opentally_connector.tally_client.requests.post",
                        _fake_post("OK"))
    with pytest.raises(TallyError) as exc:
        TallyClient("http://127.0.0.1:9000").post("<ENVELOPE/>")
    assert "not XML" in str(exc.value)


def test_company_list_falls_back_to_the_report_form(monkeypatch):
    calls = []

    def fake_post(self, xml, timeout=None):
        calls.append(xml)
        if "Export Data" in xml:                      # the fallback
            return __import__("xml.etree.ElementTree", fromlist=["ET"]).fromstring(
                "<ENVELOPE><BODY><DATA><COLLECTION>"
                "<COMPANY NAME='Acme Traders'><STARTINGFROM>20250401</STARTINGFROM></COMPANY>"
                "</COLLECTION></DATA></BODY></ENVELOPE>"
            )
        raise TallyError("gateway is running but rejected the request")

    monkeypatch.setattr(TallyClient, "post", fake_post)
    companies = TallyClient("http://127.0.0.1:9000").list_companies()
    assert len(calls) == 2, "should try the collection form, then the report form"
    assert companies[0]["name"] == "Acme Traders"


def test_first_full_sync_gets_a_longer_timeout(monkeypatch):
    seen = {}

    def fake_export(self, xml, timeout=None):
        seen["timeout"] = timeout
        return __import__("xml.etree.ElementTree", fromlist=["ET"]).fromstring("<ENVELOPE/>")

    monkeypatch.setattr(TallyClient, "_export", fake_export)
    client = TallyClient("http://127.0.0.1:9000", timeout=60)
    client.fetch_ledgers(date(2025, 4, 1), date(2025, 11, 27), 0)
    assert seen["timeout"] == 180, "a first full export needs more than 60 s"

    client.fetch_ledgers(date(2025, 4, 1), date(2025, 11, 27), 42)
    assert seen["timeout"] is None, "incremental syncs keep the normal timeout"


def test_cleaning_tally_characters_is_not_logged_as_a_warning(monkeypatch, caplog):
    """Tally routinely includes control characters; that is not a failure."""
    import logging

    body = ("<?xml version='1.0'?><ENVELOPE><BODY><DATA><COLLECTION>"
            "<LEDGER NAME='&#4;GST&#4;Sales'></LEDGER></COLLECTION></DATA></BODY></ENVELOPE>")

    class FakeResponse:
        status_code = 200
        text = body

    monkeypatch.setattr("opentally_connector.tally_client.requests.post",
                        lambda *a, **k: FakeResponse())

    with caplog.at_level(logging.INFO, logger="opentally_connector.tally_client"):
        root = TallyClient("http://127.0.0.1:9000").post("<ENVELOPE/>")

    assert list(root.iter("LEDGER"))[0].get("NAME") == "GSTSales"
    warnings = [r for r in caplog.records if r.levelno >= logging.WARNING]
    assert not warnings, "cleaning Tally's characters must not raise a warning"
