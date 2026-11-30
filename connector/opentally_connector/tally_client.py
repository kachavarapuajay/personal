"""Thin, dependency-free Tally Prime HTTP client."""
from __future__ import annotations

import logging
import re
import xml.etree.ElementTree as ET

import requests

from . import tdl

log = logging.getLogger(__name__)


class TallyError(RuntimeError):
    """Tally is unreachable, or answered with an error status."""


class TallyUnavailable(TallyError):
    """Tally's gateway stopped answering — it is stuck, busy or blocked."""


class TallyImportError(TallyError):
    """Tally answered but refused the import."""


# Tally writes control characters as numeric references (e.g. "&#4;GST"), and
# those are illegal in XML 1.0 — one of them makes ElementTree reject the whole
# response. Drop only the illegal ones; leave tabs, newlines and real text alone.
_CHAR_REF = re.compile(r"&#(x?)([0-9A-Fa-f]+);")
_RAW_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def _valid_codepoint(code: int) -> bool:
    return (
        code in (0x09, 0x0A, 0x0D)
        or 0x20 <= code <= 0xD7FF
        or 0xE000 <= code <= 0xFFFD
        or 0x10000 <= code <= 0x10FFFF
    )


def _sanitise_xml(text: str) -> tuple[str, int]:
    """Remove character references and bytes that XML forbids. Returns (xml, removed)."""
    removed = 0

    def replace(match: "re.Match[str]") -> str:
        nonlocal removed
        code = int(match.group(2), 16) if match.group(1) else int(match.group(2))
        if _valid_codepoint(code):
            return match.group(0)
        removed += 1
        return ""

    cleaned = _CHAR_REF.sub(replace, text)
    cleaned, raw = _RAW_CONTROL.subn("", cleaned)
    return cleaned, removed + raw


class TallyClient:
    def __init__(self, base_url: str = "http://127.0.0.1:9000", timeout: int = 60,
                 company: str | None = None):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.company = company or None

    # ------------------------------------------------------------ transport
    def post(self, xml: str, timeout: float | None = None) -> ET.Element:
        wait = timeout or self.timeout
        try:
            resp = requests.post(
                self.base_url,
                data=xml.encode("utf-8"),
                headers={
                    "Content-Type": "text/xml; charset=utf-8",
                    # Tally's gateway is single-threaded: never leave a
                    # half-finished exchange holding the socket open.
                    "Connection": "close",
                },
                timeout=wait,
            )
        except requests.Timeout as exc:
            raise TallyUnavailable(
                f"Tally stopped responding after {int(wait)}s. Its gateway is busy or "
                "waiting on something — close any dialog inside Tally, make sure the "
                "company is open, then let the connector try again."
            ) from exc
        except requests.RequestException as exc:
            raise TallyUnavailable(f"Cannot reach Tally at {self.base_url}: {exc}") from exc
        if resp.status_code != 200:
            raise TallyError(f"Tally returned HTTP {resp.status_code}")
        text = resp.text
        if not text.strip():
            raise TallyError("Tally returned an empty response (is a company loaded?)")

        # Tally answers with its gateway status page (plain text, not an
        # envelope) when it does not accept the request as an export — most
        # often because no company is loaded or it is not in Server mode.
        if "gateway version" in text.lower() or "license server is running" in text.lower():
            raise TallyError(
                "Tally's gateway is running but rejected the request. Open Tally, load "
                "your company, and check F1 → Settings → Advanced Configuration → "
                "TallyPrime acts as Server (port 9000). Tally said: "
                + " ".join(text.split())[:180]
            )
        if not text.lstrip().startswith("<"):
            raise TallyError(
                "Tally answered with something that is not XML: "
                + " ".join(text.split())[:180]
            )

        clean, removed = _sanitise_xml(text)
        if removed:
            # Normal for Tally (it writes things like "&#4;GST" in names).
            # Only worth a note, not a warning that looks like a failure.
            log.info(
                "Tally included %d character(s) that XML does not allow; removed them "
                "(this is normal and the export was read fine)", removed,
            )
        try:
            return ET.fromstring(clean)
        except ET.ParseError as exc:
            snippet = clean[max(0, exc.position[0] - 200): exc.position[0] + 200]
            log.error("unparseable Tally response near: %s", snippet.replace("\n", " ")[:300])
            raise TallyError(f"Tally returned invalid XML: {exc}") from exc

    # ------------------------------------------------------------ probes
    def test_connection(self) -> dict:
        root = self.post(tdl.companies_request())
        companies = [c.get("NAME") or _text(c, "NAME") for c in root.iter("COMPANY")]
        return {"reachable": True, "companies": [c for c in companies if c]}

    def probe(self, timeout: float = 5) -> bool:
        """Cheap check that the gateway is answering again."""
        try:
            self.post(tdl.license_info_request(), timeout=timeout)
            return True
        except TallyError:
            return False

    def list_companies(self) -> list[dict]:
        try:
            root = self.post(tdl.companies_request())
        except TallyError as first:
            # Some TallyPrime builds only answer the built-in report form.
            try:
                root = self.post(tdl.companies_request_fallback())
            except TallyError:
                raise first
        out = []
        for c in root.iter("COMPANY"):
            out.append(
                {
                    "name": c.get("NAME") or _text(c, "NAME"),
                    "books_from": _text(c, "STARTINGFROM"),
                    "state": _text(c, "STATENAME"),
                    "gstin": _text(c, "GSTREGISTRATIONNUMBER"),
                }
            )
        return [c for c in out if c["name"]]

    # ------------------------------------------------------------ exports
    def _export(self, xml: str, timeout: float | None = None) -> ET.Element:
        root = self.post(xml, timeout=timeout)
        status = root.findtext(".//HEADER/STATUS")
        if status is not None and status.strip() == "0":
            raise TallyError(root.findtext(".//HEADER/ERRORS") or "Tally reported failure")
        return root

    def fetch_companies_meta(self) -> dict | None:
        companies = self.list_companies()
        if not companies:
            return None
        if self.company:
            for c in companies:
                if c["name"] == self.company:
                    return c
        return companies[0]

    def fetch_ledger_groups(self) -> ET.Element:
        return self._export(tdl.ledger_groups_request(self.company))

    def fetch_ledgers(self, dfrom, dto, alter_id_gt: int = 0) -> ET.Element:
        # A first full export of a large company can take minutes on Tally's side.
        slow_ok = max(self.timeout, 180) if alter_id_gt == 0 else None
        return self._export(
            tdl.ledgers_request(self.company, dfrom, dto, alter_id_gt), timeout=slow_ok
        )

    def fetch_stock_groups(self) -> ET.Element:
        return self._export(tdl.stock_groups_request(self.company))

    def fetch_stock_items(self, dfrom, dto, alter_id_gt: int = 0) -> ET.Element:
        return self._export(tdl.stock_items_request(self.company, dfrom, dto, alter_id_gt))

    def fetch_vouchers(self, dfrom, dto, alter_id_gt: int = 0) -> ET.Element:
        slow_ok = max(self.timeout, 180) if alter_id_gt == 0 else None
        return self._export(
            tdl.vouchers_request(self.company, dfrom, dto, alter_id_gt), timeout=slow_ok
        )

    # ------------------------------------------------------------ imports
    def import_voucher_xml(self, vouchers_xml: str) -> dict:
        root = self.post(tdl.import_vouchers(self.company, vouchers_xml))
        return _import_result(root)

    def import_master_xml(self, masters_xml: str) -> dict:
        root = self.post(tdl.import_masters(self.company, masters_xml))
        return _import_result(root)


def _import_result(root: ET.Element) -> dict:
    created = int(root.findtext(".//CREATED") or 0)
    altered = int(root.findtext(".//ALTERED") or 0)
    ignored = int(root.findtext(".//IGNORED") or 0)
    exceptions = int(root.findtext(".//EXCEPTIONS") or 0)
    line_errors = [e.text.strip() for e in root.iter("LINEERROR") if e.text and e.text.strip()]
    result = {
        "created": created,
        "altered": altered,
        "ignored": ignored,
        "exceptions": exceptions,
        "errors": line_errors,
        "last_voucher_id": root.findtext(".//LASTVCHID"),
        "last_master_id": root.findtext(".//LASTMID"),
    }
    if exceptions or (created + altered) == 0:
        raise TallyImportError("; ".join(line_errors) or "Tally did not accept the voucher")
    return result


def _text(node: ET.Element, tag: str) -> str | None:
    value = node.findtext(tag)
    return value.strip() if value else None
