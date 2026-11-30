# Architecture

## The problem

Tally Prime is a desktop application with a company file on one PC. Owners and
sales teams want the numbers on a phone, and want to push orders and receipts
back. Doing that safely means three things:

1. **Read without touching the data file.** Tally exposes an XML-over-HTTP
   gateway; we only ever talk to that.
2. **Never write silently.** Vouchers created on the phone are queued, shown in
   the app, and imported by the connector — with Tally's own error text coming
   back to the person who created them.
3. **Work with Tally switched off.** Data lives in a database we control, so the
   phone still works at 9 pm when the accountant has gone home.

## Components

| Component | Language | Runs on | Responsibility |
| --- | --- | --- | --- |
| Connector | Python 3.11+ | Windows PC with Tally | Read Tally, normalise, push to backend; import queued vouchers; serve LAN API; tray UI |
| Backend | FastAPI + SQLAlchemy | Linux/Docker VPS or a spare PC | Auth, multi-company storage, reports API, outbox queue, reminders, visits |
| Core (`opentally_core`) | Python | both | SQLAlchemy models, batch apply/sync, analytics |
| Android app | Flutter | phone | Dashboards, reports, data entry, visits |

## Data flow

```
Tally Prime  ──XML──►  connector.tally_client     (requests, retries, timeouts)
                            │  ET.parse
                            ▼
                      connector.normalize          (XML -> flat records)
                            │
                 ┌──────────┴───────────┐
                 ▼                      ▼
        local SQLite cache      POST /connector/sync
        (%APPDATA%/OpenTally)   (batches of ≤500, watermark=ALTERID)
                 │                      │
                 │                      ▼
                 │              opentally_core.sync.apply_batch
                 │              (idempotent upsert by GUID / name)
                 │                      │
                 ▼                      ▼
        LAN server :9100        backend reports API
        (/api/v1/*)             (/api/v1/*)
                 └──────────┬───────────┘
                            ▼
                      Flutter app
```

Reverse path (data entry):

```
app POST /api/v1/entries  ->  OutboxEntry(status=pending)
connector GET /connector/outbox          -> marks entries "sent"
connector builds Tally XML (voucher_import.build_voucher)
connector POST Tally :9000 (Import Data) -> CREATED / LINEERROR
connector POST /connector/outbox/{id}/result -> imported | failed (+ Tally's error text)
```

## Sync protocol

* **Entities** are pushed in dependency order: `ledger_groups`, `ledgers`,
  `stock_groups`, `stock_items`, `vouchers`.
* **Watermark** — each entity has a cursor holding the highest Tally `ALTERID`
  seen. The next request carries a TDL filter `$AlterID > <watermark>`, so only
  changed records travel. `--full` resets the cursor to 0.
* **Idempotency** — the backend upserts on `(company_id, guid)` for vouchers and
  `(company_id, name)` for masters. Re-sending a batch after a timeout cannot
  duplicate rows; voucher children (lines, items, bills) are replaced wholesale.
* **Batching** — records are chunked (default 500) and pushed independently. A
  failed chunk raises, is logged, and the next cycle retries it because the
  cursor only advanced for entities that completed.
* **Voucher window** — `sync_window_days` (default 400) controls how much history
  is pulled. Masters always carry balances as on today, so closing balances stay
  current even with a short voucher window.
* **Deletes** — Tally does not give a reliable "deleted" signal over XML. A
  cancelled voucher arrives with `ISCANCELLED=Yes` and is filtered out of every
  report. Deleted masters require a `--full` sync; this is documented, not hidden.

## Why the shared core package

The LAN server must produce the same numbers as the backend, otherwise a
salesperson and the owner see different receivables. `opentally_core` owns the
models, the batch-apply logic and all analytics; the backend and the connector
both call it. The only difference is where the SQLite/Postgres file lives.

## Ageing, precisely

Receivables come from bill-wise allocations:

* `BILLTYPE = New Ref` creates an open bill on the voucher's date.
* `BILLTYPE = Agst Ref` settles that bill.
* Open amount = New Ref − Agst Ref, bucketed by days between the bill date and
  `as_on`.

If the sum of open bills differs from the ledger's closing balance (unallocated
receipts, on-account entries), the **ledger balance decides the amount** and the
bills only decide the age split; buckets are scaled so they always add up to the
ledger balance. Each party carries `reconciled` and `bills_total` so the app can
tell the difference. Unbilled balance lands in the `0-30` bucket.

## Ledger opening balance

Tally gives a closing balance as on the sync date, not an opening balance for an
arbitrary period. So:

```
closing_at_to   = ledger.closing_balance − movement(to, sync_date)
opening_at_from = closing_at_to − movement(from, to)
```

Both movements are `sum(debit) − sum(credit)` from voucher lines, which keeps
ledger reports consistent with the balances Tally shows.

## Conventions

* Amounts are stored **positive**; the voucher type carries the direction. Credit
  notes and debit notes are subtracted in reports.
* `ISDEEMEDPOSITIVE=Yes` is a debit (in both parsing and import XML).
* Import XML writes debits as negative amounts — that is Tally's own convention.
* Dates are ISO in the API, `YYYYMMDD` towards Tally.

## Tables

| Table | Purpose |
| --- | --- |
| `companies` | One row per Tally company; holds the hashed connector token |
| `sync_cursors` | Per-entity watermark and row counts |
| `ledger_groups`, `ledgers` | Masters incl. GSTIN, phone, email, balances, credit period |
| `stock_groups`, `stock_items` | Masters incl. qty, value, HSN, reorder level |
| `vouchers`, `voucher_lines`, `voucher_item_lines`, `bill_allocations` | Transaction data |
| `app_users`, `devices` | Login, roles, permission overrides |
| `outbox` | Vouchers created on the phone, with status and Tally's reply |
| `reminders`, `visits`, `follow_ups` | Sales-team features |

## Design decisions worth knowing

* **No TDL files to install.** Every collection is defined inline in the XML
  request (`connector/opentally_connector/tdl.py`), so a fresh Tally install
  works with zero setup beyond enabling the HTTP server.
* **Tokens, not sessions, for the connector.** One per company, hashed at rest,
  rotatable from the admin API.
* **PIN for LAN.** A LAN server is only as private as the Wi-Fi; the PIN is a
  speed bump, and the docs say so. Use server mode with TLS for anything else.
* **SQLite first, Postgres when you grow.** Same SQLAlchemy models; analytics are
  plain queries, no dialect-specific SQL.
