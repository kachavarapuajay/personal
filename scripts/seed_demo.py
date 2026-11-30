#!/usr/bin/env python3
"""Seed a demo company so you can try the app without Tally.

    python scripts/seed_demo.py --backend http://localhost:8000 --setup-key change-me-setup-key

It registers a company with the backend and pushes a realistic six-month dataset
through the same /connector/sync endpoint the Windows connector uses.
"""
from __future__ import annotations

import argparse
import random
from datetime import date, timedelta

import requests

CUSTOMERS = [
    ("Sharma Kirana Store", "27AACCS1234D1Z5", "9876543210", "sharma@example.com", "Maharashtra"),
    ("Patel Hardware Mart", "24AABCP5678E1Z2", "9825012345", "patel@example.com", "Gujarat"),
    ("Mehta Textiles", "27AAACM9012F1Z8", "9833344556", "mehta@example.com", "Maharashtra"),
    ("Krishna Provision", "29AABCK3456G1Z1", "9845566778", "krishna@example.com", "Karnataka"),
    ("Gupta Traders", "07AABCG7890H1Z4", "9811223344", "gupta@example.com", "Delhi"),
    ("Iyer Stationery", "33AABCI2345J1Z7", "9884455667", "iyer@example.com", "Tamil Nadu"),
    ("Walk-in Customer", "", "", "", "Maharashtra"),
    ("Desai Medical", "27AABCD6789K1Z3", "9822233445", "desai@example.com", "Maharashtra"),
]
SUPPLIERS = [
    ("Paper Mill Ltd", "27AABCP1111L1Z9", "02225678901", "sales@papermill.example", "Maharashtra"),
    ("Ink Solutions", "24AABCI2222M1Z6", "07926543210", "orders@inksolutions.example", "Gujarat"),
    ("Packaging House", "29AABCP3333N1Z2", "08041234567", "hello@packaging.example", "Karnataka"),
]
ITEMS = [
    ("A4 Paper Ream 70 GSM", "Paper", "Nos", "4802", 12, 405, 60),
    ("A3 Paper Ream", "Paper", "Nos", "4802", 12, 780, 30),
    ("Ink Cartridge Black", "Consumables", "Nos", "8443", 18, 1200, 12),
    ("Ink Cartridge Colour", "Consumables", "Nos", "8443", 18, 1650, 10),
    ("Ball Pen Blue (box)", "Stationery", "Box", "9608", 12, 320, 40),
    ("Register 200 pages", "Stationery", "Nos", "4820", 12, 180, 100),
    ("File Folder", "Stationery", "Nos", "4820", 12, 45, 200),
    ("Bubble Wrap Roll", "Packaging", "Roll", "3923", 18, 640, 25),
    ("Carton Box Medium", "Packaging", "Nos", "4819", 12, 38, 500),
    ("Stapler", "Stationery", "Nos", "8305", 18, 210, 35),
]
GROUPS = [
    ("Current Assets", "Assets"),
    ("Sundry Debtors", "Current Assets"),
    ("Current Liabilities", "Liabilities"),
    ("Sundry Creditors", "Current Liabilities"),
    ("Bank Accounts", "Current Assets"),
    ("Cash-in-Hand", "Current Assets"),
    ("Duties & Taxes", "Current Liabilities"),
    ("Sales Accounts", "Direct Incomes"),
    ("Purchase Accounts", "Direct Expenses"),
    ("Indirect Expenses", "Expenses"),
    ("Direct Expenses", "Expenses"),
]


def push(backend: str, token: str, entity: str, records: list, watermark: int) -> dict:
    resp = requests.post(
        f"{backend}/connector/sync",
        headers={"X-Company-Token": token},
        json={"entity": entity, "records": records, "watermark": watermark},
        timeout=60,
    )
    resp.raise_for_status()
    return resp.json()


def build_dataset(today: date) -> dict:
    rng = random.Random(20251125)
    start = today - timedelta(days=200)

    groups = [{"name": name, "parent": parent} for name, parent in GROUPS]
    ledgers = [
        {"name": "Sales", "parent": "Sales Accounts"},
        {"name": "Purchase", "parent": "Purchase Accounts"},
        {"name": "HDFC Bank", "parent": "Bank Accounts", "closing_balance": 412500},
        {"name": "Cash", "parent": "Cash-in-Hand", "closing_balance": 28750},
        {"name": "CGST Output", "parent": "Duties & Taxes"},
        {"name": "SGST Output", "parent": "Duties & Taxes"},
        {"name": "IGST Output", "parent": "Duties & Taxes"},
        {"name": "CGST Input", "parent": "Duties & Taxes"},
        {"name": "SGST Input", "parent": "Duties & Taxes"},
        {"name": "Rent", "parent": "Indirect Expenses", "closing_balance": 180000},
        {"name": "Salaries", "parent": "Indirect Expenses", "closing_balance": 465000},
        {"name": "Freight", "parent": "Direct Expenses", "closing_balance": 32000},
    ]
    balances: dict[str, float] = {}
    open_bills: dict[str, list[dict]] = {}
    for name, gstin, phone, email, state in CUSTOMERS:
        ledgers.append(
            {
                "name": name, "parent": "Sundry Debtors", "gstin": gstin or None,
                "phone": phone or None, "email": email or None, "state": state,
                "is_billwise": True, "balance_as_on": today.isoformat(),
            }
        )
    for name, gstin, phone, email, state in SUPPLIERS:
        ledgers.append(
            {
                "name": name, "parent": "Sundry Creditors", "gstin": gstin,
                "phone": phone, "email": email, "state": state, "is_billwise": True,
                "balance_as_on": today.isoformat(),
            }
        )

    stock_items = [
        {
            "name": name, "parent": group, "uom": uom, "hsn": hsn, "gst_rate": gst,
            "closing_qty": rng.randint(0, 220), "reorder_level": reorder,
        }
        for name, group, uom, hsn, gst, _rate, reorder in ITEMS
    ]
    for item in stock_items:
        item["closing_value"] = round(item["closing_qty"] * rng.uniform(30, 900), 2)

    vouchers: list[dict] = []
    bill_seq = 0
    day = start
    while day <= today:
        # 1-3 sales invoices most weekdays
        for _ in range(rng.randint(0, 3)):
            customer = rng.choice(CUSTOMERS)
            picks = rng.sample(ITEMS, k=rng.randint(1, 3))
            lines, items, total = [], [], 0.0
            for name, _group, uom, _hsn, gst, rate, _reorder in picks:
                qty = rng.randint(1, 25)
                amount = round(qty * rate, 2)
                total += amount
                items.append({"stock_item": name, "qty": qty, "rate": rate, "amount": amount, "uom": uom})
                lines.append({"ledger_name": name, "amount": amount})
            tax = round(total * 0.18, 2)
            inter_state = customer[4] != "Maharashtra"
            bill_seq += 1
            bill_no = f"INV-{bill_seq:04d}"
            ledger_entries = [
                {"ledger_name": customer[0], "amount": round(total + tax, 2), "is_debit": True, "is_party": True},
                {"ledger_name": "Sales", "amount": total},
            ]
            if inter_state:
                ledger_entries.append({"ledger_name": "IGST Output", "amount": tax})
            else:
                ledger_entries.append({"ledger_name": "CGST Output", "amount": round(tax / 2, 2)})
                ledger_entries.append({"ledger_name": "SGST Output", "amount": round(tax / 2, 2)})
            vouchers.append(
                {
                    "guid": f"demo-sale-{bill_seq}",
                    "date": day.isoformat(),
                    "voucher_type": "Sales",
                    "number": bill_no,
                    "party_ledger": customer[0],
                    "amount": round(total + tax, 2),
                    "narration": f"Sale to {customer[0]}",
                    "lines": ledger_entries,
                    "items": items,
                    "bills": [
                        {"ledger_name": customer[0], "bill_name": bill_no, "bill_type": "New Ref",
                         "amount": round(total + tax, 2)}
                    ],
                }
            )
            invoice_total = round(total + tax, 2)
            balances[customer[0]] = balances.get(customer[0], 0) + invoice_total
            open_bills.setdefault(customer[0], []).append(
                {"bill": bill_no, "date": day, "amount": invoice_total}
            )

        # a receipt every few days
        if day.day % 4 == 0:
            customer = rng.choice([c for c in CUSTOMERS if c[1]])
            if open_bills.get(customer[0]):
                oldest = open_bills[customer[0]][0]
                amount = round(min(oldest["amount"], oldest["amount"] * rng.uniform(0.4, 1.0)), 2)
                balances[customer[0]] = max(balances.get(customer[0], 0) - amount, 0)
                oldest["amount"] = round(oldest["amount"] - amount, 2)
                if oldest["amount"] <= 0.05:
                    open_bills[customer[0]].pop(0)
                vouchers.append(
                    {
                        "guid": f"demo-rcpt-{day.isoformat()}-{customer[0][:6]}",
                        "date": day.isoformat(),
                        "voucher_type": "Receipt",
                        "number": f"RCT-{day.isoformat()}",
                        "party_ledger": customer[0],
                        "amount": amount,
                        "narration": "Payment received",
                        "lines": [
                            {"ledger_name": "HDFC Bank", "amount": amount, "is_debit": True},
                            {"ledger_name": customer[0], "amount": amount, "is_party": True},
                        ],
                        "bills": [
                            {"ledger_name": customer[0], "bill_name": oldest["bill"],
                             "bill_type": "Agst Ref", "amount": amount}
                        ],
                    }
                )

        # a purchase every week
        if day.weekday() == 2:
            supplier = rng.choice(SUPPLIERS)
            picks = rng.sample(ITEMS, k=2)
            items, total = [], 0.0
            for name, _group, uom, _hsn, _gst, rate, _reorder in picks:
                qty = rng.randint(10, 60)
                amount = round(qty * rate * 0.7, 2)
                total += amount
                items.append({"stock_item": name, "qty": qty, "rate": round(rate * 0.7, 2),
                              "amount": amount, "uom": uom})
            bill_no = f"PI-{day.isoformat()}"
            purchase_total = round(total * 1.18, 2)
            balances[supplier[0]] = balances.get(supplier[0], 0) - purchase_total
            open_bills.setdefault(supplier[0], []).append(
                {"bill": bill_no, "date": day, "amount": purchase_total}
            )
            vouchers.append(
                {
                    "guid": f"demo-purch-{day.isoformat()}-{supplier[0][:6]}",
                    "date": day.isoformat(),
                    "voucher_type": "Purchase",
                    "number": bill_no,
                    "party_ledger": supplier[0],
                    "amount": purchase_total,
                    "narration": "Stock purchase",
                    "lines": [
                        {"ledger_name": supplier[0], "amount": purchase_total, "is_party": True},
                        {"ledger_name": "Purchase", "amount": total, "is_debit": True},
                        {"ledger_name": "CGST Input", "amount": round(total * 0.09, 2), "is_debit": True},
                        {"ledger_name": "SGST Input", "amount": round(total * 0.09, 2), "is_debit": True},
                    ],
                    "items": items,
                    "bills": [{"ledger_name": supplier[0], "bill_name": bill_no,
                               "bill_type": "New Ref", "amount": purchase_total}],
                }
            )

        # an order or two for the sales team to chase
        if day.day % 9 == 0:
            customer = rng.choice([c for c in CUSTOMERS if c[1]])
            vouchers.append(
                {
                    "guid": f"demo-order-{day.isoformat()}",
                    "date": day.isoformat(),
                    "voucher_type": "Sales Order",
                    "number": f"SO-{day.isoformat()}",
                    "party_ledger": customer[0],
                    "amount": 18500,
                    "narration": "Order booked on visit",
                    "lines": [{"ledger_name": customer[0], "amount": 18500, "is_party": True}],
                }
            )
        day += timedelta(days=1)

    for ledger in ledgers:
        if ledger["name"] in balances:
            ledger["closing_balance"] = round(balances[ledger["name"]], 2)

    return {"groups": groups, "ledgers": ledgers, "stock_items": stock_items, "vouchers": vouchers}


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed a demo company into OpenTally")
    parser.add_argument("--backend", default="http://localhost:8000")
    parser.add_argument("--setup-key", default="change-me-setup-key")
    parser.add_argument("--company", default="Demo Traders")
    args = parser.parse_args()

    backend = args.backend.rstrip("/")
    reg = requests.post(
        f"{backend}/connector/register",
        json={"tally_name": args.company, "display_name": args.company,
              "gstin": "27AABCD1234E1Z5", "state": "Maharashtra",
              "setup_key": args.setup_key},
        timeout=30,
    )
    reg.raise_for_status()
    token = reg.json()["token"]
    print(f"registered {args.company} ({reg.json()['company_id']})")

    data = build_dataset(date.today())
    for entity, records in (
        ("ledger_groups", data["groups"]),
        ("ledgers", data["ledgers"]),
        ("stock_items", data["stock_items"]),
        ("vouchers", data["vouchers"]),
    ):
        result = push(backend, token, entity, records, watermark=1)
        print(f"  {entity:<14} accepted={result['accepted']}")

    print("\nNow sign in on the app:")
    print(f"  server : {backend}")
    print(f"  email  : admin@example.com  (change it after first login)")
    print(f"  password: admin12345")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
