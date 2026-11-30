def test_create_order_queues_entry(client, admin_headers, seeded):
    payload = {
        "kind": "sales_order",
        "payload": {
            "party": "Suresh Stores",
            "items": [{"item": "A4 Paper Ream", "qty": 5, "rate": 410}],
            "narration": "Order from app",
        },
    }
    resp = client.post("/api/v1/entries", headers=admin_headers, json=payload)
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["status"] == "pending"
    assert body["id"] > 0


def test_validation_blocks_empty_items(client, admin_headers, seeded):
    resp = client.post("/api/v1/entries", headers=admin_headers,
                       json={"kind": "sales_invoice", "payload": {"party": "X", "items": []}})
    assert resp.status_code == 422


def test_unbalanced_journal_rejected(client, admin_headers, seeded):
    resp = client.post("/api/v1/entries", headers=admin_headers, json={
        "kind": "journal",
        "payload": {"lines": [{"ledger": "Rent", "amount": 100, "is_debit": True},
                              {"ledger": "HDFC Bank", "amount": 90}]},
    })
    assert resp.status_code == 422


def test_connector_picks_up_outbox(client, seeded, admin_headers):
    resp = client.get("/connector/outbox", headers=seeded["headers"])
    assert resp.status_code == 200
    entries = resp.json()["entries"]
    assert len(entries) >= 1
    entry = entries[0]
    assert entry["kind"] == "sales_order"

    result = client.post(f"/connector/outbox/{entry['id']}/result", headers=seeded["headers"],
                         json={"status": "imported", "tally_voucher_number": "SO-42"})
    assert result.status_code == 200

    listing = client.get("/api/v1/entries", headers=admin_headers)
    statuses = {e["id"]: e["status"] for e in listing.json()["entries"]}
    assert statuses[entry["id"]] == "imported"


def test_same_client_id_is_queued_once(client, admin_headers, seeded):
    """An offline queue that retries must not create two vouchers."""
    payload = {
        "kind": "receipt",
        "client_id": "8f14e45f-ea0a-4c1f-9c1a-000000000001",
        "payload": {"party": "Ramesh Traders", "amount": 500, "bank_ledger": "HDFC Bank"},
    }
    first = client.post("/api/v1/entries", headers=admin_headers, json=payload)
    second = client.post("/api/v1/entries", headers=admin_headers, json=payload)

    assert first.status_code == 201, first.text
    assert second.json()["duplicate"] is True
    assert second.json()["id"] == first.json()["id"]
