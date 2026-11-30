"""Tally sends character references that XML 1.0 forbids (e.g. "&#4;GST").
One of them used to abort the whole sync with a ParseError."""
import types

import pytest

from opentally_connector.tally_client import TallyClient, TallyError, _sanitise_xml


def test_illegal_character_references_are_dropped():
    xml, removed = _sanitise_xml("<ENVELOPE><NAME>&#4;GST&#12;Registration</NAME></ENVELOPE>")
    assert removed == 2
    assert "GSTRegistration" in xml
    assert "&#4;" not in xml


def test_legal_references_are_kept():
    xml, removed = _sanitise_xml("<A>&#65;&#x20AC;&#9;tab</A>")
    assert removed == 0
    assert xml == "<A>&#65;&#x20AC;&#9;tab</A>"


def test_raw_control_bytes_are_removed():
    xml, removed = _sanitise_xml("<A>a\x04b\x1fc</A>")
    assert removed == 2
    assert xml == "<A>abc</A>"


def test_newlines_and_tabs_survive():
    xml, removed = _sanitise_xml("<A>line1\nline2\tend</A>")
    assert removed == 0
    assert "\n" in xml and "\t" in xml


def test_post_parses_a_response_with_stray_control_characters(monkeypatch):
    """The real failure: a ledger group response containing &#4;."""
    body = (
        "<?xml version=\"1.0\"?><ENVELOPE><BODY><DATA><COLLECTION>"
        "<GROUP NAME=\"Sundry Debtors\"><PARENT>&#4;Assets</PARENT></GROUP>"
        "</COLLECTION></DATA></BODY></ENVELOPE>"
    )

    class FakeResponse:
        status_code = 200
        text = body

    monkeypatch.setattr(
        "opentally_connector.tally_client.requests.post",
        lambda *a, **k: FakeResponse(),
    )

    root = TallyClient("http://127.0.0.1:9000").post("<ENVELOPE/>")
    groups = list(root.iter("GROUP"))
    assert groups[0].get("NAME") == "Sundry Debtors"
    assert groups[0].findtext("PARENT") == "Assets"


def test_genuinely_broken_xml_still_raises(monkeypatch):
    class FakeResponse:
        status_code = 200
        text = "<ENVELOPE><UNCLOSED>"

    monkeypatch.setattr(
        "opentally_connector.tally_client.requests.post",
        lambda *a, **k: FakeResponse(),
    )
    with pytest.raises(TallyError):
        TallyClient("http://127.0.0.1:9000").post("<ENVELOPE/>")
