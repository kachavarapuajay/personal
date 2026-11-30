import xml.etree.ElementTree as ET
from pathlib import Path

from opentally_connector.normalize import (
    max_alter_id,
    parse_groups,
    parse_ledgers,
    parse_stock_items,
    parse_vouchers,
)

FIXTURES = Path(__file__).parent / "fixtures"


def load(name):
    return ET.fromstring((FIXTURES / name).read_text())


def test_parse_ledgers():
    ledgers = parse_ledgers(load("ledgers.xml"))
    assert len(ledgers) == 3
    ramesh = ledgers[0]
    assert ramesh["name"] == "Ramesh Traders"
    assert ramesh["parent"] == "Sundry Debtors"
    assert ramesh["gstin"] == "27AABCU9603R1ZM"
    assert ramesh["phone"] == "9876543210"
    assert ramesh["closing_balance"] == 25000.0
    assert ramesh["is_billwise"] is True
    assert ramesh["credit_period_days"] == 30
    assert ramesh["alter_id"] == 12


def test_parse_groups():
    groups = parse_groups(load("groups.xml"))
    assert {g["name"] for g in groups} == {"Sundry Debtors", "Current Assets", "Bank Accounts"}
    assert groups[0]["parent"] == "Current Assets"


def test_parse_stock_items_splits_quantity_and_unit():
    items = parse_stock_items(load("stock.xml"))
    assert items[0]["name"] == "A4 Paper Ream"
    assert items[0]["closing_qty"] == 120.0
    assert items[0]["uom"] == "Nos"
    assert items[0]["reorder_level"] == 50.0


def test_parse_vouchers_signs_and_children():
    vouchers = parse_vouchers(load("vouchers.xml"))
    assert len(vouchers) == 3
    sale = vouchers[0]
    assert sale["guid"] == "vch-1"
    assert sale["date"] == "2025-10-05"
    assert sale["voucher_type"] == "Sales"
    assert sale["amount"] == 45000.0            # always positive; type carries the sign
    assert sale["party_ledger"] == "Ramesh Traders"
    assert len(sale["lines"]) == 4
    party_line = next(l for l in sale["lines"] if l["is_party"])
    assert party_line["is_debit"] is True
    assert party_line["amount"] == 45000.0
    assert sale["items"][0]["qty"] == 100.0
    assert sale["items"][0]["rate"] == 405.0
    assert sale["bills"][0]["bill_name"] == "INV-1"
    assert sale["bills"][0]["bill_type"] == "New Ref"

    receipt = vouchers[1]
    assert receipt["bills"][0]["bill_type"] == "Agst Ref"
    assert receipt["amount"] == 20000.0


def test_parse_vouchers_handles_dashed_dates():
    vouchers = parse_vouchers(load("vouchers.xml"))
    assert vouchers[2]["date"] == "2025-09-01"


def test_party_falls_back_to_debit_line():
    vouchers = parse_vouchers(load("vouchers.xml"))
    assert vouchers[2]["party_ledger"] == "Suresh Stores"


def test_max_alter_id():
    assert max_alter_id(parse_vouchers(load("vouchers.xml"))) == 56
