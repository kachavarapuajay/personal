"""A hung request wedges Tally's single-threaded gateway.

Observed in the field: one export stalls, then every later request times out
too, because they queue behind it. The connector must stop, not hammer.
"""
from datetime import date

import pytest

from opentally_connector.tally_client import TallyClient, TallyError, TallyUnavailable


def test_timeout_raises_tally_unavailable(monkeypatch):
    import requests

    def boom(*a, **k):
        raise requests.exceptions.ReadTimeout("read timed out")

    monkeypatch.setattr("opentally_connector.tally_client.requests.post", boom)

    with pytest.raises(TallyUnavailable) as exc:
        TallyClient("http://127.0.0.1:9000", timeout=60).post("<ENVELOPE/>")
    message = str(exc.value)
    assert "stopped responding" in message
    assert "close any dialog" in message.lower()
    assert isinstance(exc.value, TallyError)


def test_requests_close_the_connection(monkeypatch):
    """Tally's gateway must not be left holding a half-finished exchange."""
    seen = {}

    class FakeResponse:
        status_code = 200
        text = "<ENVELOPE><BODY><DATA></DATA></BODY></ENVELOPE>"

    def capture(url, data=None, headers=None, timeout=None, **k):
        seen.update(headers or {})
        return FakeResponse()

    monkeypatch.setattr("opentally_connector.tally_client.requests.post", capture)
    TallyClient("http://127.0.0.1:9000").post("<ENVELOPE/>")
    assert seen.get("Connection") == "close"


def test_probe_reports_whether_tally_is_back(monkeypatch):
    client = TallyClient("http://127.0.0.1:9000")

    monkeypatch.setattr(TallyClient, "post", lambda self, xml, timeout=None: (_ for _ in ()).throw(TallyUnavailable("hung")))
    assert client.probe() is False


def test_masters_use_the_derived_collection_idiom():
    """A base collection plus <FETCH>*</FETCH> cannot name a field this build
    does not have — the failure that stalled the gateway in the field."""
    from opentally_connector import tdl

    for xml in (
        tdl.ledgers_request("Acme", date(2025, 4, 1), date(2025, 11, 27)),
        tdl.stock_items_request("Acme", date(2025, 4, 1), date(2025, 11, 27)),
        tdl.vouchers_request("Acme", date(2025, 4, 1), date(2025, 11, 27)),
        tdl.stock_groups_request("Acme"),
    ):
        assert "<SOURCECOLLECTION>" in xml
        assert "<FETCH>*</FETCH>" in xml
        assert "<FETCH>NAME" not in xml, "never enumerate fields in a FETCH"
        assert "<SVEXPORTFORMAT>" in xml
        assert "<SVCURRENTCOMPANY>Acme</SVCURRENTCOMPANY>" in xml

    ledgers = tdl.ledgers_request("Acme", date(2025, 4, 1), date(2025, 11, 27))
    assert "<ID>OpenTallyLedgers Details</ID>" in ledgers, "the ID must be the derived collection"
    assert "<TYPE>Ledger</TYPE>" in ledgers


def test_incremental_filter_survives_on_the_base_collection():
    from opentally_connector import tdl

    xml = tdl.ledgers_request("Acme", date(2025, 4, 1), date(2025, 11, 27), alter_id_gt=42)
    assert "$AlterID &gt; 42" in xml
    assert "<FILTER>" in xml


def test_probe_uses_the_cheap_license_request(monkeypatch):
    from opentally_connector import tdl
    from opentally_connector.tally_client import TallyClient

    seen = {}
    monkeypatch.setattr(TallyClient, "post",
                        lambda self, xml, timeout=None: seen.setdefault("xml", xml) or None)
    TallyClient("http://127.0.0.1:9000").probe()
    assert "$$LicenseInfo" in seen["xml"]
    assert "$$LicenseInfo" in tdl.license_info_request()
