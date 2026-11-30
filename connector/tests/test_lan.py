from fastapi.testclient import TestClient

from opentally_connector.lan import create_lan_app
from opentally_connector.sync import SyncEngine


def _client(config, fake_tally):
    config.backend_url = ""  # LAN-only install: no server to talk to
    engine = SyncEngine(config, tally=fake_tally)
    engine.run()  # seed the local cache from fixtures
    app = create_lan_app(config, engine.Session)
    return TestClient(app), engine


def test_ping_is_public(config, fake_tally):
    client, _ = _client(config, fake_tally)
    resp = client.get("/lan/ping")
    assert resp.status_code == 200
    assert resp.json()["mode"] == "lan"


def test_login_rejects_wrong_pin(config, fake_tally):
    client, _ = _client(config, fake_tally)
    assert client.post("/api/v1/auth/login", json={"pin": "0000"}).status_code == 401
    assert client.post("/api/v1/auth/login", json={"pin": "4321"}).status_code == 200


def test_dashboard_needs_pin(config, fake_tally):
    client, _ = _client(config, fake_tally)
    assert client.get("/api/v1/dashboard").status_code == 401
    resp = client.get("/api/v1/dashboard", headers={"X-LAN-PIN": "4321"},
                      params={"from": "2025-04-01", "to": "2025-11-25"})
    assert resp.status_code == 200
    assert resp.json()["sales"] == 63000.0


def test_outstanding_matches_backend(config, fake_tally):
    client, _ = _client(config, fake_tally)
    resp = client.get("/api/v1/outstanding", headers={"Authorization": "Bearer 4321"},
                      params={"side": "receivable", "as_on": "2025-11-25"})
    assert resp.status_code == 200
    assert resp.json()["total"] == 43000.0


def test_create_entry_queues_locally(config, fake_tally):
    client, engine = _client(config, fake_tally)
    resp = client.post("/api/v1/entries", headers={"X-LAN-PIN": "4321"}, json={
        "kind": "sales_order",
        "payload": {"party": "Ramesh Traders", "items": [{"item": "A4 Paper Ream", "qty": 3, "rate": 410}]},
    })
    assert resp.status_code == 201, resp.text
    listing = client.get("/api/v1/entries", headers={"X-LAN-PIN": "4321"})
    assert listing.json()["entries"][0]["status"] == "pending"

    imported, failed = engine.process_outbox()
    assert (imported, failed) == (1, 0)


def test_entry_requires_party(config, fake_tally):
    client, _ = _client(config, fake_tally)
    resp = client.post("/api/v1/entries", headers={"X-LAN-PIN": "4321"},
                       json={"kind": "receipt", "payload": {"amount": 100}})
    assert resp.status_code == 422


def test_lan_reminder_uses_outstanding(config, fake_tally):
    client, _ = _client(config, fake_tally)
    resp = client.post("/api/v1/reminders", headers={"X-LAN-PIN": "4321"},
                       json={"party": "Ramesh Traders", "channel": "whatsapp"})
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["amount"] == 25000.0
    assert "Ramesh Traders" in body["message"]
    assert body["links"]["whatsapp"].startswith("https://wa.me/919876543210")


def test_lan_visit_flow(config, fake_tally):
    client, _ = _client(config, fake_tally)
    headers = {"X-LAN-PIN": "4321"}

    first = client.post("/api/v1/visits/checkin", headers=headers,
                        json={"party": "Ramesh Traders", "notes": "demo"})
    assert first.status_code == 201, first.text
    visit_id = first.json()["id"]

    duplicate = client.post("/api/v1/visits/checkin", headers=headers,
                            json={"party": "Suresh Stores"})
    assert duplicate.status_code == 409

    out = client.post(f"/api/v1/visits/{visit_id}/checkout", headers=headers, json={})
    assert out.status_code == 200
    assert "minutes_at_customer" in out.json()

    listing = client.get("/api/v1/visits", headers=headers)
    assert listing.status_code == 200
    assert listing.json()["visits"][0]["party"] == "Ramesh Traders"


def test_lan_followup_flow(config, fake_tally):
    client, _ = _client(config, fake_tally)
    headers = {"X-LAN-PIN": "4321"}

    created = client.post("/api/v1/followups", headers=headers,
                          json={"party": "Suresh Stores", "due_at": "2025-12-01T10:00:00"})
    assert created.status_code == 201, created.text
    fid = created.json()["id"]

    listing = client.get("/api/v1/followups", headers=headers)
    assert listing.status_code == 200
    assert listing.json()["followups"][0]["party"] == "Suresh Stores"

    done = client.post(f"/api/v1/followups/{fid}/done", headers=headers)
    assert done.json()["status"] == "done"


def test_lan_entry_is_idempotent(config, fake_tally):
    """The offline queue retries; the LAN server must not double-book."""
    client, _ = _client(config, fake_tally)
    headers = {"X-LAN-PIN": "4321"}
    body = {
        "kind": "receipt",
        "client_id": "offline-abc-1",
        "payload": {"party": "Ramesh Traders", "amount": 250},
    }
    first = client.post("/api/v1/entries", headers=headers, json=body)
    second = client.post("/api/v1/entries", headers=headers, json=body)

    assert first.status_code == 201, first.text
    assert second.json()["duplicate"] is True
    assert second.json()["id"] == first.json()["id"]
