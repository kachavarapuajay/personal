from datetime import date, timedelta


def test_sync_cursors(client, seeded):
    resp = client.get("/connector/cursors", headers=seeded["headers"])
    assert resp.status_code == 200
    entities = {e["entity"] for e in resp.json()["entities"]}
    assert {"ledgers", "vouchers", "stock_items"} <= entities


def test_dashboard(client, admin_headers):
    resp = client.get("/api/v1/dashboard", headers=admin_headers,
                      params={"from": "2025-04-01", "to": "2025-11-25"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["sales"] == 63000.0
    assert body["purchase"] == 32000.0
    assert body["receipts"] == 20000.0
    assert body["receivable"] == 43000.0
    assert body["payable"] == 32000.0
    assert body["cash_bank"] == 125000.0
    assert body["counts"]["orders"] == 1
    assert len(body["trend"]) >= 2


def test_receivable_ageing(client, admin_headers):
    resp = client.get("/api/v1/outstanding", headers=admin_headers,
                      params={"side": "receivable", "as_on": "2025-11-25"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 43000.0
    parties = {p["party"]: p for p in body["parties"]}
    ramesh = parties["Ramesh Traders"]
    assert ramesh["amount"] == 25000.0
    assert ramesh["bills"][0]["bill"] == "INV-1"
    assert ramesh["bills"][0]["amount"] == 25000.0
    assert sum(body["buckets"].values()) == body["total"]


def test_payable(client, admin_headers):
    resp = client.get("/api/v1/outstanding", headers=admin_headers, params={"side": "payable"})
    assert resp.status_code == 200
    assert resp.json()["total"] == 32000.0


def test_sales_analysis_by_item(client, admin_headers):
    resp = client.get("/api/v1/analysis", headers=admin_headers,
                      params={"kind": "sales", "group_by": "item", "from": "2025-04-01", "to": "2025-11-25"})
    assert resp.status_code == 200
    rows = {r["key"]: r for r in resp.json()["rows"]}
    assert rows["A4 Paper Ream"]["amount"] == 40500.0
    assert rows["A4 Paper Ream"]["qty"] == 100.0


def test_ledger_report(client, admin_headers):
    resp = client.get("/api/v1/ledger/Ramesh Traders", headers=admin_headers,
                      params={"from": "2025-04-01", "to": "2025-11-25"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["closing"] == 25000.0
    assert body["opening"] == 0.0
    assert len(body["transactions"]) == 2


def test_gst_summary(client, admin_headers):
    resp = client.get("/api/v1/gst", headers=admin_headers,
                      params={"from": "2025-04-01", "to": "2025-11-25"})
    assert resp.status_code == 200
    october = next(m for m in resp.json()["months"] if m["month"] == "2025-10")
    assert october["output_tax_total"] == 4500.0
    assert october["output_taxable"] == 40500.0
    assert october["b2b_taxable"] == 40500.0


def test_stock(client, admin_headers):
    resp = client.get("/api/v1/stock", headers=admin_headers, params={"low_only": True})
    assert resp.status_code == 200
    items = resp.json()["items"]
    assert [i["item"] for i in items] == ["Ink Cartridge"]


def test_daybook(client, admin_headers):
    resp = client.get("/api/v1/daybook", headers=admin_headers,
                      params={"from": "2025-09-01", "to": "2025-11-30"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["count"] == 5
    assert {t["type"] for t in body["voucher_types"]} >= {"Sales", "Receipt", "Purchase"}


def test_party_360(client, admin_headers):
    resp = client.get("/api/v1/parties/Ramesh Traders", headers=admin_headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["balance"] == 25000.0
    assert body["avg_payment_days"] is not None
    assert body["top_items"][0]["item"] == "A4 Paper Ream"


def test_unknown_party_404(client, admin_headers):
    assert client.get("/api/v1/parties/Nobody", headers=admin_headers).status_code == 404


def test_bootstrap(client, admin_headers):
    resp = client.get("/api/v1/bootstrap", headers=admin_headers)
    assert resp.status_code == 200
    assert resp.json()["company"]["name"] == "Acme Traders Pvt Ltd"
