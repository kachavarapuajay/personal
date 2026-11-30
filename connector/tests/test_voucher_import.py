import xml.etree.ElementTree as ET

import pytest

from opentally_connector.voucher_import import VoucherBuildError, build_voucher


def _parse(xml):
    return ET.fromstring(xml)


def test_sales_invoice_balances():
    xml = build_voucher("sales_invoice", {
        "party": "Ramesh Traders", "date": "2025-11-25", "number": "INV-9",
        "items": [{"item": "A4 Paper Ream", "qty": 5, "rate": 410, "uom": "Nos"}],
        "taxes": [{"ledger": "CGST Output", "amount": 123}, {"ledger": "SGST Output", "amount": 123}],
    })
    root = _parse(xml)
    voucher = root.find("VOUCHER")
    assert voucher.get("VCHTYPE") == "Sales"
    assert voucher.findtext("DATE") == "20251125"
    assert voucher.findtext("VOUCHERNUMBER") == "INV-9"

    entries = voucher.findall("ALLLEDGERENTRIES.LIST")
    total = sum(float(e.findtext("AMOUNT")) for e in entries)
    assert round(total, 2) == 0.0  # debits and credits cancel out

    party = next(e for e in entries if e.findtext("LEDGERNAME") == "Ramesh Traders")
    assert party.findtext("ISDEEMEDPOSITIVE") == "Yes"
    assert float(party.findtext("AMOUNT")) == -2296.0  # 2050 + 246

    item = voucher.find("ALLINVENTORYENTRIES.LIST")
    assert item.findtext("ACTUALQTY") == "5 Nos"
    assert float(item.findtext("AMOUNT")) == -2050.0
    assert voucher.find("BILLALLOCATIONS.LIST") is not None


def test_purchase_invoice_flips_signs():
    xml = build_voucher("purchase_invoice", {
        "party": "Paper Mill Ltd", "date": "2025-11-20",
        "items": [{"item": "A4 Paper Ream", "qty": 10, "rate": 300}],
    })
    voucher = _parse(xml).find("VOUCHER")
    party = next(e for e in voucher.findall("ALLLEDGERENTRIES.LIST")
                 if e.findtext("LEDGERNAME") == "Paper Mill Ltd")
    assert party.findtext("ISDEEMEDPOSITIVE") == "No"
    assert float(party.findtext("AMOUNT")) == 3000.0
    assert float(voucher.find("ALLINVENTORYENTRIES.LIST").findtext("AMOUNT")) == 3000.0


def test_receipt_debits_bank_credits_party():
    xml = build_voucher("receipt", {
        "party": "Ramesh Traders", "date": "2025-11-25", "amount": 20000,
        "bank_ledger": "HDFC Bank",
        "bills": [{"bill": "INV-1", "amount": 20000, "type": "Agst Ref"}],
    })
    voucher = _parse(xml).find("VOUCHER")
    entries = {e.findtext("LEDGERNAME"): e for e in voucher.findall("ALLLEDGERENTRIES.LIST")}
    assert entries["HDFC Bank"].findtext("ISDEEMEDPOSITIVE") == "Yes"
    assert float(entries["HDFC Bank"].findtext("AMOUNT")) == -20000.0
    assert entries["Ramesh Traders"].findtext("ISDEEMEDPOSITIVE") == "No"
    bill = voucher.find("BILLALLOCATIONS.LIST")
    assert bill.findtext("BILLTYPE") == "Agst Ref"


def test_journal_lines():
    xml = build_voucher("journal", {
        "date": "2025-11-25",
        "lines": [
            {"ledger": "Rent", "amount": 5000, "is_debit": True},
            {"ledger": "HDFC Bank", "amount": 5000, "is_debit": False},
        ],
    })
    entries = _parse(xml).find("VOUCHER").findall("ALLLEDGERENTRIES.LIST")
    assert sum(float(e.findtext("AMOUNT")) for e in entries) == 0.0


def test_ledger_master():
    xml = build_voucher("ledger_create", {"name": "New Customer", "parent": "Sundry Debtors",
                                          "gstin": "27AAAAA0000A1Z5", "phone": "9999999999"})
    ledger = _parse(xml).find("LEDGER")
    assert ledger.get("NAME") == "New Customer"
    assert ledger.get("ACTION") == "Create"
    assert ledger.findtext("PARENT") == "Sundry Debtors"


def test_missing_items_raises():
    with pytest.raises(VoucherBuildError):
        build_voucher("sales_invoice", {"party": "X", "items": []})


def test_unknown_kind_raises():
    with pytest.raises(VoucherBuildError):
        build_voucher("teleport", {})
