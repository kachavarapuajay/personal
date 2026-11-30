import os
import tempfile

os.environ["OPENTALLY_DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/test.db"
os.environ["OPENTALLY_JWT_SECRET"] = "test-secret"
os.environ["OPENTALLY_SETUP_KEY"] = "setup-test-key"
os.environ["OPENTALLY_ADMIN_EMAIL"] = "admin@opentally.dev"
os.environ["OPENTALLY_ADMIN_PASSWORD"] = "admin12345"

import pytest
from fastapi.testclient import TestClient

from app.main import app

SETUP_KEY = "setup-test-key"


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="session")
def admin_headers(client):
    resp = client.post("/api/v1/auth/login", json={"email": "admin@opentally.dev", "password": "admin12345"})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


@pytest.fixture(scope="session")
def company(client):
    resp = client.post(
        "/connector/register",
        json={"tally_name": "Acme Traders", "gstin": "27AABCU9603R1ZM", "state": "Maharashtra",
              "setup_key": SETUP_KEY},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


@pytest.fixture(scope="session")
def seeded(client, company):
    headers = {"X-Company-Token": company["token"]}

    def push(entity, records, watermark):
        r = client.post("/connector/sync", headers=headers,
                        json={"entity": entity, "records": records, "watermark": watermark})
        assert r.status_code == 200, r.text
        return r.json()

    push("company", [{"tally_name": "Acme Traders", "display_name": "Acme Traders Pvt Ltd",
                      "gstin": "27AABCU9603R1ZM", "state": "Maharashtra"}], 1)
    push("ledger_groups", [
        {"name": "Current Assets", "parent": "Assets"},
        {"name": "Sundry Debtors", "parent": "Current Assets"},
        {"name": "Current Liabilities", "parent": "Liabilities"},
        {"name": "Sundry Creditors", "parent": "Current Liabilities"},
        {"name": "Sales Accounts", "parent": "Direct Incomes"},
        {"name": "Bank Accounts", "parent": "Current Assets"},
        {"name": "Duties & Taxes", "parent": "Current Liabilities"},
        {"name": "Indirect Expenses", "parent": "Expenses"},
    ], 2)
    push("ledgers", [
        {"name": "Ramesh Traders", "parent": "Sundry Debtors", "closing_balance": 25000,
         "phone": "9876543210", "email": "ramesh@example.com", "gstin": "27AABCU9603R1ZM",
         "balance_as_on": "2025-11-25"},
        {"name": "Suresh Stores", "parent": "Sundry Debtors", "closing_balance": 18000,
         "phone": "9812345678", "balance_as_on": "2025-11-25"},
        {"name": "Paper Mill Ltd", "parent": "Sundry Creditors", "closing_balance": -32000,
         "balance_as_on": "2025-11-25"},
        {"name": "Sales", "parent": "Sales Accounts", "closing_balance": -58500},
        {"name": "HDFC Bank", "parent": "Bank Accounts", "closing_balance": 125000},
        {"name": "CGST Output", "parent": "Duties & Taxes", "closing_balance": -2250},
        {"name": "SGST Output", "parent": "Duties & Taxes", "closing_balance": -2250},
        {"name": "Rent", "parent": "Indirect Expenses", "closing_balance": 15000},
    ], 3)
    push("stock_items", [
        {"name": "A4 Paper Ream", "parent": "Paper", "uom": "Nos", "closing_qty": 120,
         "closing_value": 36000, "reorder_level": 50, "hsn": "4802", "gst_rate": 12},
        {"name": "Ink Cartridge", "parent": "Consumables", "uom": "Nos", "closing_qty": 8,
         "closing_value": 9600, "reorder_level": 10},
    ], 4)
    push("vouchers", [
        {"guid": "v1", "date": "2025-10-05", "voucher_type": "Sales", "number": "INV-1",
         "party_ledger": "Ramesh Traders", "amount": 45000,
         "lines": [{"ledger_name": "Ramesh Traders", "amount": 45000, "is_debit": True, "is_party": True},
                   {"ledger_name": "Sales", "amount": 40500},
                   {"ledger_name": "CGST Output", "amount": 2250},
                   {"ledger_name": "SGST Output", "amount": 2250}],
         "items": [{"stock_item": "A4 Paper Ream", "qty": 100, "rate": 405, "amount": 40500}],
         "bills": [{"ledger_name": "Ramesh Traders", "bill_name": "INV-1", "bill_type": "New Ref",
                    "amount": 45000}]},
        {"guid": "v2", "date": "2025-11-10", "voucher_type": "Receipt", "number": "RCT-1",
         "party_ledger": "Ramesh Traders", "amount": 20000,
         "lines": [{"ledger_name": "Ramesh Traders", "amount": 20000, "is_party": True},
                   {"ledger_name": "HDFC Bank", "amount": 20000, "is_debit": True}],
         "bills": [{"ledger_name": "Ramesh Traders", "bill_name": "INV-1", "bill_type": "Agst Ref",
                    "amount": 20000}]},
        {"guid": "v3", "date": "2025-09-01", "voucher_type": "Sales", "number": "INV-2",
         "party_ledger": "Suresh Stores", "amount": 18000,
         "lines": [{"ledger_name": "Suresh Stores", "amount": 18000, "is_debit": True, "is_party": True},
                   {"ledger_name": "Sales", "amount": 18000}],
         "items": [{"stock_item": "Ink Cartridge", "qty": 15, "rate": 1200, "amount": 18000}],
         "bills": [{"ledger_name": "Suresh Stores", "bill_name": "INV-2", "bill_type": "New Ref",
                    "amount": 18000}]},
        {"guid": "v4", "date": "2025-11-12", "voucher_type": "Purchase", "number": "PI-1",
         "party_ledger": "Paper Mill Ltd", "amount": 32000,
         "lines": [{"ledger_name": "Paper Mill Ltd", "amount": 32000, "is_party": True},
                   {"ledger_name": "Purchase", "amount": 32000, "is_debit": True}]},
        {"guid": "v5", "date": "2025-11-15", "voucher_type": "Sales Order", "number": "SO-1",
         "party_ledger": "Suresh Stores", "amount": 12000,
         "lines": [{"ledger_name": "Suresh Stores", "amount": 12000, "is_party": True}]},
    ], 5)
    return {"headers": headers, "company_id": company["company_id"]}
