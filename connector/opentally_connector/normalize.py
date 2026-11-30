"""Turn Tally's XML export into the flat records the core package stores."""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET

from opentally_core.utils import money, num, parse_tally_date


def _text(node: ET.Element, *tags: str) -> str | None:
    for tag in tags:
        value = node.findtext(tag)
        if value is not None and value.strip():
            return value.strip()
        attr = node.get(tag)
        if attr and attr.strip():
            return attr.strip()
    return None


def _days(value: str | None) -> int | None:
    """Credit period arrives as '30 Days' (or '30')."""
    if not value:
        return None
    match = re.search(r"\d+", value)
    return int(match.group()) if match else None


def _yes(value: str | None) -> bool:
    return (value or "").strip().lower() in ("yes", "1", "true", "y")


def _split_qty(value: str | None) -> tuple[float, str | None]:
    """Tally writes quantities as '100 Nos'."""
    if not value:
        return 0.0, None
    text = value.strip()
    head, _, tail = text.partition(" ")
    if not tail:
        # '100.00Nos' or plain '100'
        digits = "".join(ch for ch in head if ch.isdigit() or ch in ".-")
        unit = head[len(digits):].strip() or None
        return num(digits), unit
    return num(head), tail.strip() or None


def _split_rate(value: str | None) -> float:
    """Tally writes rates as '405.00/Nos'."""
    if not value:
        return 0.0
    return num(str(value).split("/")[0])


def parse_groups(root: ET.Element) -> list[dict]:
    out = []
    for node in root.iter("GROUP"):
        name = _text(node, "NAME")
        if not name:
            continue
        out.append({"name": name, "parent": _text(node, "PARENT"), "guid": _text(node, "GUID")})
    return out


def parse_ledgers(root: ET.Element) -> list[dict]:
    out = []
    for node in root.iter("LEDGER"):
        name = _text(node, "NAME")
        if not name:
            continue
        out.append(
            {
                "name": name,
                "guid": _text(node, "GUID"),
                "parent": _text(node, "PARENT"),
                "gstin": _text(node, "PARTYGSTIN"),
                "phone": _text(node, "LEDGERPHONE", "LEDGERMOBILE"),
                "email": _text(node, "EMAIL"),
                "contact": _text(node, "LEDGERCONTACT"),
                "state": _text(node, "STATENAME"),
                "opening_balance": money(_text(node, "OPENINGBALANCE")),
                "closing_balance": money(_text(node, "CLOSINGBALANCE")),
                "is_billwise": _yes(_text(node, "ISBILLWISEON")),
                "credit_period_days": _days(_text(node, "BILLCREDITPERIOD")),
                "alter_id": int(num(_text(node, "ALTERID"), 0)),
            }
        )
    return out


def parse_stock_groups(root: ET.Element) -> list[dict]:
    out = []
    for node in root.iter("STOCKGROUP"):
        name = _text(node, "NAME")
        if not name:
            continue
        out.append({"name": name, "parent": _text(node, "PARENT"), "guid": _text(node, "GUID")})
    return out


def parse_stock_items(root: ET.Element) -> list[dict]:
    out = []
    for node in root.iter("STOCKITEM"):
        name = _text(node, "NAME")
        if not name:
            continue
        closing_qty, uom = _split_qty(_text(node, "CLOSINGBALANCE"))
        opening_qty, opening_uom = _split_qty(_text(node, "OPENINGBALANCE"))
        out.append(
            {
                "name": name,
                "guid": _text(node, "GUID"),
                "parent": _text(node, "PARENT"),
                "category": _text(node, "CATEGORY"),
                "uom": uom or opening_uom or _text(node, "BASEUNITS"),
                "hsn": _text(node, "HSNCODE"),
                "closing_qty": closing_qty,
                "closing_value": money(_text(node, "CLOSINGVALUE")),
                "opening_qty": opening_qty,
                "opening_value": money(_text(node, "OPENINGVALUE")),
                "reorder_level": num(_text(node, "REORDERLEVEL"), 0) or None,
                "alter_id": int(num(_text(node, "ALTERID"), 0)),
            }
        )
    return out


def _parse_lines(node: ET.Element, party: str | None) -> list[dict]:
    lines = []
    for entry in node.findall("ALLLEDGERENTRIES.LIST"):
        ledger = _text(entry, "LEDGERNAME")
        if not ledger:
            continue
        lines.append(
            {
                "ledger_name": ledger,
                "amount": money(abs(num(_text(entry, "AMOUNT")))),
                "is_debit": _yes(_text(entry, "ISDEEMEDPOSITIVE")),
                "is_party": bool(party) and ledger.strip().lower() == party.strip().lower(),
            }
        )
    return lines


def _parse_items(node: ET.Element) -> list[dict]:
    items = []
    for entry in node.findall("ALLINVENTORYENTRIES.LIST"):
        name = _text(entry, "STOCKITEMNAME")
        if not name:
            continue
        qty, uom = _split_qty(_text(entry, "ACTUALQTY") or _text(entry, "BILLEDQTY"))
        items.append(
            {
                "stock_item": name,
                "qty": abs(qty),
                "rate": abs(_split_rate(_text(entry, "RATE"))),
                "amount": money(abs(num(_text(entry, "AMOUNT")))),
                "uom": uom,
                "godown": _text(entry, "GODOWNNAME"),
                "hsn": _text(entry, "HSNCODE"),
                "gst_rate": None,
            }
        )
    return items


def _parse_bills(node: ET.Element, party: str | None) -> list[dict]:
    bills = []
    for entry in node.findall("BILLALLOCATIONS.LIST"):
        name = _text(entry, "NAME")
        if not name:
            continue
        bills.append(
            {
                "ledger_name": party or "",
                "bill_name": name,
                "bill_type": _text(entry, "BILLTYPE") or "New Ref",
                "amount": money(abs(num(_text(entry, "AMOUNT")))),
            }
        )
    return bills


def parse_vouchers(root: ET.Element) -> list[dict]:
    out = []
    for node in root.iter("VOUCHER"):
        guid = _text(node, "GUID")
        vdate = parse_tally_date(_text(node, "DATE"))
        vtype = _text(node, "VOUCHERTYPENAME")
        if not guid or vdate is None or not vtype:
            continue
        party = _text(node, "PARTYLEDGERNAME")
        lines = _parse_lines(node, party)
        if not party:
            debit_line = next((l for l in lines if l["is_debit"]), None)
            party = debit_line["ledger_name"] if debit_line else None
            for line in lines:
                line["is_party"] = bool(party) and line["ledger_name"] == party
        amount = money(abs(num(_text(node, "AMOUNT"))))
        if not amount:
            amount = money(sum(l["amount"] for l in lines if l["is_party"]) or sum(
                l["amount"] for l in lines if l["is_debit"]
            ))
        out.append(
            {
                "guid": guid,
                "alter_id": int(num(_text(node, "ALTERID"), 0)),
                "master_id": int(num(_text(node, "MASTERID"), 0)) or None,
                "date": vdate.isoformat(),
                "voucher_type": vtype,
                "number": _text(node, "VOUCHERNUMBER"),
                "reference": _text(node, "REFERENCE"),
                "party_ledger": party,
                "narration": _text(node, "NARRATION"),
                "amount": amount,
                "place_of_supply": _text(node, "PLACEOFSUPPLY"),
                "is_cancelled": _yes(_text(node, "ISCANCELLED")),
                "is_optional": _yes(_text(node, "ISOPTIONAL")),
                "lines": lines,
                "items": _parse_items(node),
                "bills": _parse_bills(node, party),
            }
        )
    return out


def max_alter_id(records: list[dict]) -> int:
    return max((int(r.get("alter_id") or 0) for r in records), default=0)
