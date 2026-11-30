def test_reminder_uses_outstanding(client, admin_headers):
    resp = client.post("/api/v1/reminders", headers=admin_headers,
                       json={"party": "Ramesh Traders", "channel": "whatsapp"})
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["amount"] == 25000.0
    assert "Ramesh Traders" in body["message"]
    assert body["links"]["whatsapp"].startswith("https://wa.me/919876543210")
    assert "INV-1" in body["message"]


def test_reminder_for_unknown_party(client, admin_headers):
    resp = client.post("/api/v1/reminders", headers=admin_headers, json={"party": "Ghost"})
    assert resp.status_code == 404


def test_salesperson_permissions(client, admin_headers):
    created = client.post("/api/v1/team", headers=admin_headers, json={
        "email": "rep@opentally.dev", "name": "Rep", "password": "rep12345678", "role": "salesperson",
    })
    assert created.status_code == 201, created.text

    login = client.post("/api/v1/auth/login", json={"email": "rep@opentally.dev", "password": "rep12345678"})
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    assert client.get("/api/v1/dashboard", headers=headers).status_code == 200
    assert client.get("/api/v1/gst", headers=headers).status_code == 403
    assert client.get("/api/v1/team", headers=headers).status_code == 403
    assert client.get("/api/v1/outstanding", headers=headers).status_code == 200


def test_visit_flow(client, admin_headers):
    checkin = client.post("/api/v1/visits/checkin", headers=admin_headers,
                          json={"party": "Suresh Stores", "lat": 19.07, "lng": 72.87, "notes": "demo"})
    assert checkin.status_code == 201, checkin.text
    visit_id = checkin.json()["id"]

    duplicate = client.post("/api/v1/visits/checkin", headers=admin_headers, json={"party": "Ramesh Traders"})
    assert duplicate.status_code == 409

    out = client.post(f"/api/v1/visits/{visit_id}/checkout", headers=admin_headers,
                      json={"notes": "order placed"})
    assert out.status_code == 200

    listing = client.get("/api/v1/visits", headers=admin_headers)
    assert listing.status_code == 200
    assert listing.json()["visits"][0]["party"] == "Suresh Stores"


def test_followup_flow(client, admin_headers):
    created = client.post("/api/v1/followups", headers=admin_headers,
                          json={"party": "Suresh Stores", "due_at": "2025-12-01T10:00:00", "note": "call"})
    assert created.status_code == 201
    fid = created.json()["id"]
    assert client.get("/api/v1/followups", headers=admin_headers).json()["followups"]
    assert client.post(f"/api/v1/followups/{fid}/done", headers=admin_headers).json()["status"] == "done"


def test_admin_stats(client, admin_headers):
    resp = client.get("/api/v1/admin/stats", headers=admin_headers)
    assert resp.status_code == 200
    assert resp.json()["vouchers"] >= 5
