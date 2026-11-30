def test_login_and_me(client, admin_headers):
    resp = client.get("/api/v1/auth/me", headers=admin_headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["user"]["role"] == "owner"
    assert "*" in body["user"]["permissions"]


def test_bad_password(client):
    resp = client.post("/api/v1/auth/login", json={"email": "admin@opentally.dev", "password": "nope"})
    assert resp.status_code == 401


def test_missing_token(client):
    assert client.get("/api/v1/dashboard").status_code == 401


def test_refresh_flow(client):
    login = client.post("/api/v1/auth/login", json={"email": "admin@opentally.dev", "password": "admin12345"})
    refresh = login.json()["refresh_token"]
    resp = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh})
    assert resp.status_code == 200
    assert resp.json()["access_token"]


def test_connector_token_required(client):
    assert client.post("/connector/sync", json={"entity": "ledgers", "records": []}).status_code == 401
    bad = client.post("/connector/sync", headers={"X-Company-Token": "nope"},
                      json={"entity": "ledgers", "records": []})
    assert bad.status_code == 401


def test_register_requires_setup_key(client):
    resp = client.post("/connector/register", json={"tally_name": "X", "setup_key": "wrong"})
    assert resp.status_code == 403
