# OpenTally

**An open-source Tally Prime companion for Android and Windows.** A Windows
connector pulls your books out of Tally Prime, a self-hosted backend stores them,
and an Android app gives you dashboards, receivables, stock, GST and data entry
from your phone — even when Tally is switched off.

It is built as a free, self-hosted alternative to commercial Tally mobile apps
such as Biz Analyst. Feature parity is the goal, not a claim: see
[docs/FEATURE-MATRIX.md](docs/FEATURE-MATRIX.md) for exactly what is implemented
today.

```
┌──────────────────┐   XML over HTTP    ┌────────────────────┐
│  Tally Prime     │◄──────────────────►│ Windows connector  │
│  (port 9000)     │   :9000            │ (tray app, Python) │
└──────────────────┘                    └──────┬─────────────┘
                                               │  HTTPS  /connector/*
                                    ┌──────────▼───────────┐
                                    │  OpenTally backend   │  FastAPI + Postgres/SQLite
                                    │  sync + reports API  │
                                    └──────────┬───────────┘
                                               │  HTTPS  /api/v1/*
                                    ┌──────────▼───────────┐
                                    │  Android app         │  Flutter
                                    └──────────────────────┘

LAN mode skips the backend: the connector serves the same /api/v1 routes on
http://<pc-ip>:9100 and the phone talks to it directly.
```

## What works today

* **Sync** — companies, ledger groups, ledgers (with GSTIN, phone, email,
  balances, credit period), stock groups, stock items (qty, value, HSN, reorder
  level), vouchers with ledger lines, inventory lines and bill-wise references.
  Incremental by Tally `ALTERID`, batched, idempotent, resumable.
* **Reports** — dashboard, receivables/payables with ageing buckets, sales and
  purchase analysis (customer / item / item group / customer group / month),
  ledger with running balance, daybook, GST output-vs-input summary, stock value
  with low-stock and dead-stock, pending orders, cash & bank, expenses, party 360,
  inactive customers and items.
* **Data entry** — sales orders, sales invoices, purchase orders, purchase
  invoices, receipts, payments, journals, delivery notes, receipt notes, new
  ledgers and new items. Everything is queued and imported into Tally by the
  connector; Tally stays the source of truth.
* **Sales team** — GPS check-in/check-out with duration and notes, follow-ups,
  role-based access (owner / manager / salesperson / auditor) with per-user
  permission overrides.
* **Reminders** — one-tap outstanding reminder text with WhatsApp / email / SMS
  share links, bill-wise detail and optional bank details.
* **Two deployment modes** — self-hosted server (works anywhere, offline Tally)
  or office LAN (no cloud, no internet).

## Quick start

### 1. Backend (5 minutes)

```bash
cd backend
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env          # then edit secrets
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Or with Docker:

```bash
cd deploy && cp .env.example .env && docker compose up -d
```

The first start creates an owner account (`OPENTALLY_ADMIN_EMAIL` /
`OPENTALLY_ADMIN_PASSWORD`). **Change that password immediately.**

### 2. Connector (Windows PC that runs Tally)

In Tally Prime: **F1 → Settings → Advanced Configuration → TallyPrime acts as
Server (or Both), port 9000**, and keep the company open. Full steps with
screenshots-in-words: [docs/TALLY-SETUP.md](docs/TALLY-SETUP.md).

Then double-click **Setup.exe** (Windows build) and use the wizard: it finds
Tally, asks for your OpenTally email and password — the same ones you use in the
phone app — authorises the PC and runs the first sync. No setup key, no command
line.

```powershell
cd connector
py -m venv .venv; .venv\Scripts\activate
pip install -r requirements.txt
python -m opentally_connector register --backend https://tally.example.com --setup-key <key>
python -m opentally_connector test-tally
python -m opentally_connector sync --full
python -m opentally_connector tray          # run quietly from the system tray
```

Build a single `OpenTallyConnector.exe` with
[`connector/build/build.ps1`](connector/build/build.ps1), and the installer /
MSI with `connector/build/installer.iss` and `installer.wxs`
([details](docs/BUILD.md)).

### 3. Android app

A **prebuilt release APK** is attached to this delivery
(`OpenTally-0.1.0-arm64.apk`, 22 MB, arm64, signed with the debug key — sideload
it directly). To build it yourself:

```bash
cd app
flutter pub get
flutter build apk --release --target-platform android-arm64
```

Then sign in either with the server URL + email/password, or with the
connector's LAN address + PIN.

Windows binaries (`.exe`, installer, `.msi`) must be compiled on Windows — see
[docs/BUILD.md](docs/BUILD.md), or let `.github/workflows/build.yml` produce all
three artifacts on a real Windows runner.

### 4. No Tally? Try the demo

```bash
python scripts/seed_demo.py --backend http://localhost:8000 --setup-key <key>
```

That registers a "Demo Traders" company with ~370 vouchers, 8 customers,
3 suppliers and 10 stock items so every screen has something to show.

## Repo layout

```
backend/                 FastAPI service: auth, sync endpoints, reports, outbox
  app/routers/           auth · sync (connector) · reports · entries · reminders · team · admin
connector/               Windows agent: Tally XML client, sync engine, tray, LAN server
  opentally_connector/   tally_client · tdl · normalize · sync · voucher_import · lan · tray · cli
packages/opentally_core/ Shared models, sync engine and analytics used by both
app/                     Flutter Android app
docs/                    architecture, Tally setup, API, feature matrix, security, roadmap
scripts/                 demo seeder, dev helpers
deploy/                  Dockerfile, docker-compose, systemd unit, nginx sample
```

`opentally_core` is the important idea: the backend and the connector's LAN
server run the **same** analytics code against the same schema, so a report looks
identical whether you are on the server or standing in the office.

## Tests

```bash
cd backend   && python -m pytest -q     # 28 tests: auth, sync, reports, outbox, team, reminders
cd connector && python -m pytest -q     # 28 tests: XML parsing, import XML, sync, LAN server
cd app       && flutter test            # formatting helpers
```

The suites run offline — Tally and the network are faked, so they are safe in CI.

## Configuration

Backend (`backend/.env`, prefix `OPENTALLY_`): `DATABASE_URL`, `JWT_SECRET`,
`SETUP_KEY`, `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `ACCESS_TOKEN_MINUTES`,
`CORS_ORIGINS`, optional `SMTP_*`.

Connector (`%APPDATA%\OpenTally\connector.json`, editable from the tray's
Settings window): `tally_url`, `tally_company`, `backend_url`, `company_token`,
`lan_enabled`, `lan_port`, `lan_pin`, `sync_interval_seconds`,
`sync_window_days`, `import_outbox`.

## Known limitations

* Reports are computed from synced vouchers, not from Tally's own report engine.
  Numbers reconcile in the tests, but for statutory filing check Tally itself.
* No P&L or balance-sheet statement view yet (ledger-level reporting only).
* Reminders are generated and shared through WhatsApp/email/SMS links; there is
  no WhatsApp Business API integration or background scheduler.
* The app needs a reachable backend or LAN connector — there is no offline cache
  on the phone yet.
* Android only (no iOS build in this repo), and godown-wise stock reports are not
  implemented (godown is captured on voucher lines).
* Voucher import requires the ledger, item and voucher-type names to already
  exist in Tally. Failures come back to the app with Tally's `LINEERROR` text.

## License

AGPL-3.0-or-later. See [LICENSE](LICENSE).

## Disclaimer

OpenTally is an independent project. It is not affiliated with, endorsed by, or
supported by Tally Solutions, or by Khatabook / Biz Analyst. "Tally", "Tally
Prime", "Biz Analyst" and other marks belong to their respective owners. Always
keep your own backups of Tally data before pointing any integration at it.
