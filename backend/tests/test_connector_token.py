"""The setup wizard authorises a PC with the owner's normal login."""


import pytest


@pytest.fixture(scope="module")
def owner_headers(client, admin_headers, seeded):
    """A separate owner, so authorising a connector does not repoint the shared admin."""
    client.post("/api/v1/team", headers=admin_headers, json={
        "email": "wizard-owner@opentally.dev", "password": "owner12345678", "role": "owner",
    })
    login = client.post("/api/v1/auth/login",
                        json={"email": "wizard-owner@opentally.dev", "password": "owner12345678"})
    assert login.status_code == 200, login.text
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_owner_can_authorise_a_connector(client, owner_headers):
    resp = client.post(
        "/connector/token",
        headers=owner_headers,
        json={"tally_name": "Wizard Traders", "state": "Maharashtra"},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["token"] and body["company_id"]

    # the minted token is a working connector credential
    cursors = client.get("/connector/cursors", headers={"X-Company-Token": body["token"]})
    assert cursors.status_code == 200
    assert cursors.json()["company"] == "Wizard Traders"


def test_authorising_again_rotates_the_token(client, owner_headers):
    first = client.post("/connector/token", headers=owner_headers,
                        json={"tally_name": "Rotate Traders"}).json()["token"]
    second = client.post("/connector/token", headers=owner_headers,
                         json={"tally_name": "Rotate Traders"}).json()["token"]
    assert first != second
    assert client.get("/connector/cursors", headers={"X-Company-Token": first}).status_code == 401
    assert client.get("/connector/cursors", headers={"X-Company-Token": second}).status_code == 200


def test_salesperson_cannot_authorise_a_connector(client, admin_headers):
    client.post("/api/v1/team", headers=admin_headers, json={
        "email": "wizard-rep@opentally.dev", "password": "rep12345678", "role": "salesperson",
    })
    login = client.post("/api/v1/auth/login",
                        json={"email": "wizard-rep@opentally.dev", "password": "rep12345678"})
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    resp = client.post("/connector/token", headers=headers, json={"tally_name": "Nope Traders"})
    assert resp.status_code == 403


def test_token_endpoint_requires_a_login(client):
    resp = client.post("/connector/token", json={"tally_name": "Anonymous Traders"})
    assert resp.status_code == 401
