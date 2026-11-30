"""HTTP client for the OpenTally backend (cloud/server mode)."""
from __future__ import annotations

import logging
import time

import requests

from . import __version__

log = logging.getLogger(__name__)


class BackendError(RuntimeError):
    pass


class BackendClient:
    def __init__(self, base_url: str, token: str = "", verify_tls: bool = True, timeout: int = 60):
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.verify = verify_tls
        self.timeout = timeout
        self.session = requests.Session()

    # ------------------------------------------------------------------ http
    def _headers(self) -> dict:
        headers = {"X-Connector-Version": __version__, "Accept": "application/json"}
        if self.token:
            headers["X-Company-Token"] = self.token
        return headers

    def _request(self, method: str, path: str, *, retries: int = 3, headers: dict | None = None, **kwargs):
        url = f"{self.base_url}{path}"
        last_error: Exception | None = None
        for attempt in range(1, retries + 1):
            try:
                resp = self.session.request(
                    method, url, headers={**self._headers(), **(headers or {})},
                    timeout=self.timeout, verify=self.verify, **kwargs
                )
            except requests.RequestException as exc:
                last_error = exc
                log.warning("backend %s %s failed (%s/%s): %s", method, path, attempt, retries, exc)
                time.sleep(min(2 ** attempt, 10))
                continue
            if resp.status_code >= 500:
                last_error = BackendError(f"{resp.status_code}: {resp.text[:200]}")
                time.sleep(min(2 ** attempt, 10))
                continue
            if resp.status_code >= 400:
                raise BackendError(f"{method} {path} -> {resp.status_code}: {resp.text[:300]}")
            return resp.json()
        raise BackendError(f"{method} {path} failed after {retries} attempts: {last_error}")

    # ------------------------------------------------------------------ api
    def login(self, email: str, password: str) -> str:
        """Sign in as a user; returns an access token for one-off authorisation."""
        data = self._request(
            "POST", "/api/v1/auth/login", json={"email": email, "password": password}
        )
        return data["access_token"]

    def mint_token(
        self,
        access_token: str,
        tally_name: str,
        gstin: str | None = None,
        state: str | None = None,
        display_name: str | None = None,
    ) -> dict:
        """Authorise this PC with the owner's normal login (no setup key)."""
        return self._request(
            "POST",
            "/connector/token",
            headers={"Authorization": f"Bearer {access_token}"},
            json={
                "tally_name": tally_name,
                "display_name": display_name or tally_name,
                "gstin": gstin,
                "state": state,
            },
        )

    def register(self, tally_name: str, setup_key: str, gstin: str | None = None,
                 state: str | None = None, display_name: str | None = None) -> dict:
        payload = {
            "tally_name": tally_name,
            "display_name": display_name or tally_name,
            "gstin": gstin,
            "state": state,
            "setup_key": setup_key,
            "connector_version": __version__,
        }
        return self._request("POST", "/connector/register", json=payload)

    def push(self, entity: str, records: list[dict], watermark: int, full: bool = False) -> dict:
        payload = {
            "entity": entity,
            "records": records,
            "watermark": watermark,
            "full": full,
            "connector_version": __version__,
        }
        return self._request("POST", "/connector/sync", json=payload)

    def cursors(self) -> dict:
        return self._request("GET", "/connector/cursors")

    def pending_outbox(self, limit: int = 10) -> list[dict]:
        return self._request("GET", "/connector/outbox", params={"limit": limit}).get("entries", [])

    def outbox_result(self, entry_id: int, status: str, voucher_number: str | None = None,
                      error: str | None = None) -> dict:
        return self._request(
            "POST",
            f"/connector/outbox/{entry_id}/result",
            json={"status": status, "tally_voucher_number": voucher_number, "error": error},
        )

    def heartbeat(self, status: str = "ok", tally_reachable: bool = True, message: str | None = None) -> dict:
        return self._request(
            "POST",
            "/connector/heartbeat",
            json={
                "status": status,
                "connector_version": __version__,
                "tally_reachable": tally_reachable,
                "message": message,
            },
        )
