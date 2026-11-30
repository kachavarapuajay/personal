# Security

## What this system holds

Your complete sales, purchase, receivable and stock data, plus customer phone
numbers and GSTINs. Treat the backend database and the connector's config file as
sensitive.

## Credentials

| Secret | Where it lives | Notes |
| --- | --- | --- |
| `OPENTALLY_JWT_SECRET` | backend `.env` | Signs app tokens. Use 32+ random bytes. Rotating it logs everyone out. |
| `OPENTALLY_SETUP_KEY` | backend `.env` | Only used once per connector to obtain a token. Long and random; rotate after installs. |
| Company token | backend (SHA-256 hash) + connector `connector.json` | Plaintext exists only on the connector PC. Rotate via `/api/v1/admin/companies/{id}/rotate-token`. |
| User passwords | backend | PBKDF2-HMAC-SHA256, 240 000 rounds, per-user salt. |
| LAN PIN | connector `connector.json` | Short by design (typing on a phone). Not a substitute for TLS. |

`connector.json` is written with mode `0600` on POSIX; on Windows it inherits
`%APPDATA%` ACLs — keep the Windows account password-protected and use a
non-admin account for Tally.

## Network exposure

* **Tally's port 9000** must stay on localhost. It has no authentication at all:
  anyone who can reach it can read and write your books. If you must expose it,
  restrict it with Windows Firewall to the connector machine only.
* **Connector port 9100 (LAN mode)** — PIN protected, plain HTTP. Fine on a
  trusted office Wi-Fi; do not port-forward it. For remote access use server mode
  behind TLS.
* **Backend** — put it behind nginx/Caddy with HTTPS. Do not run uvicorn on a
  public port without a TLS terminator. Set `CORS_ORIGINS` to your app's origins
  instead of `*` once you know them.

## Authorisation

Every endpoint checks a permission, not just a login. `salesperson` cannot read
GST, team management or the full reports set. Company scoping is enforced in
`current_company`: a non-owner can only reach their own `company_id`.

## Data in transit and at rest

* Connector → backend: HTTPS (`verify_tls` defaults to true; set false only for a
  self-signed cert on your own LAN).
* Backend → Postgres/SQLite: whatever you configure; use a local socket or a
  private network.
* Backups contain everything. Encrypt them (`age`, `gpg`, or Postgres'
  built-in encryption at the disk level).

## Write path safety

* Nothing writes to Tally except `OutboxEntry` rows the connector pulls.
* Every write is attributed (`created_by`) and visible in the app with its status.
* Tally's own `LINEERROR` text is passed back verbatim, so a wrong ledger name
  surfaces as a readable error instead of a silent failure.
* Duplicate protection: batches are idempotent by GUID; the outbox marks an entry
  `sent` before import and `imported` only after Tally confirms `CREATED`/`ALTERED`.

## Hardening checklist for a real deployment

- [ ] Change the bootstrap admin password; create a separate owner account.
- [ ] 32+ byte `JWT_SECRET`, unique `SETUP_KEY`, both from a password manager.
- [ ] HTTPS with a real certificate; HSTS on.
- [ ] `CORS_ORIGINS` restricted.
- [ ] Postgres, not SQLite, once more than a couple of people use it.
- [ ] Nightly `pg_dump` to encrypted off-site storage; test a restore.
- [ ] LAN PIN changed from `1234`.
- [ ] Tally port 9000 firewalled to localhost.
- [ ] Tally data backed up before the first full sync.
- [ ] Audit `GET /api/v1/admin/companies` monthly for unexpected companies.

## Reporting a vulnerability

Open a private security advisory on the repository (GitHub → Security → Advisories)
rather than a public issue. Please include a reproduction against the current
`main` and the impact you expect.
