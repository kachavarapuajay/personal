# API reference

Base URL: `https://your-server` (server mode) or `http://<pc-ip>:9100` (LAN mode).
Both expose the same `/api/v1` routes; the connector additionally exposes
`/lan/ping`.

Interactive docs: `/docs` (Swagger) and `/openapi.json`.

## Authentication

**App users (server mode)**

```http
POST /api/v1/auth/login
{"email": "owner@example.com", "password": "…"}

200 {"access_token": "…", "refresh_token": "…", "token_type": "bearer",
     "user": {"id": 1, "role": "owner", "permissions": ["*"]}}
```

Send `Authorization: Bearer <access_token>`. Access tokens last 12 h by default;
refresh with `POST /api/v1/auth/refresh {"refresh_token": "…"}`.

**LAN mode** — same route, `{"pin": "1234"}`; the PIN is the token.

**Connector** — `X-Company-Token: <token>` on every `/connector/*` call.

## Auth endpoints

| Method | Path | Notes |
| --- | --- | --- |
| POST | `/api/v1/auth/login` | email+password, or `pin` in LAN mode |
| POST | `/api/v1/auth/refresh` | new access token |
| GET | `/api/v1/auth/me` | user, role, permissions, company |
| POST | `/api/v1/auth/change-password` | current + new password |
| POST | `/api/v1/auth/devices` | register a phone for push later |

## Reports

All accept `from` / `to` (ISO dates, default = financial year to today) unless
noted.

| Method | Path | Returns |
| --- | --- | --- |
| GET | `/api/v1/bootstrap` | company, user, permissions, counts — call this first |
| GET | `/api/v1/dashboard` | sales, purchase, receipts, payments, orders, receivable/payable (+overdue), cash_bank, counts, monthly trend, top customers/items |
| GET | `/api/v1/outstanding?side=receivable\|payable&as_on=&search=` | total, overdue, ageing buckets, parties with open bills |
| GET | `/api/v1/parties?side=&search=&limit=` | ledger list with balances |
| GET | `/api/v1/parties/{name}` | party 360: ageing, sales 12 m, last sale, avg payment days, top items, recent vouchers, visits, follow-ups |
| GET | `/api/v1/ledger/{name}?from=&to=` | opening, closing, debit/credit totals, transactions with running balance |
| GET | `/api/v1/analysis?kind=sales\|purchase&group_by=customer\|item\|stock_group\|ledger_group\|month` | rows with amount, qty, count, share |
| GET | `/api/v1/gst` | per-month output/input tax, net payable, B2B/B2C split |
| GET | `/api/v1/stock?low_only=` | items with qty, value, reorder level, low-stock flag |
| GET | `/api/v1/stock/movement?days=30` | fast-moving, dead stock, dead-stock value |
| GET | `/api/v1/daybook?types=Sales,Receipt` | vouchers with type counts |
| GET | `/api/v1/vouchers/{id}` | one voucher with lines, items, bill references |
| GET | `/api/v1/orders/pending` | open sales/purchase orders |
| GET | `/api/v1/cash-bank` | cash and bank ledgers with balances |
| GET | `/api/v1/expenses` | expense ledgers by amount |
| GET | `/api/v1/inactive/customers?days=60` | customers with no sale in the window |
| GET | `/api/v1/inactive/items?days=30` | items not sold in the window |

## Data entry

```http
POST /api/v1/entries
{
  "kind": "sales_invoice",
  "payload": {
    "party": "Sharma Kirana Store",
    "date": "2025-11-25",
    "items": [{"item": "A4 Paper Ream 70 GSM", "qty": 5, "rate": 405}],
    "taxes": [{"ledger": "CGST Output", "amount": 182.25},
              {"ledger": "SGST Output", "amount": 182.25}],
    "narration": "Delivered by hand"
  }
}

201 {"id": 12, "kind": "sales_invoice", "status": "pending",
     "message": "Queued. It will reach Tally on the next connector sync."}
```

`kind` is one of `sales_order`, `sales_invoice`, `purchase_order`,
`purchase_invoice`, `receipt`, `payment`, `journal`, `delivery_note`,
`receipt_note`, `ledger_create`, `item_create`.

| Method | Path | Notes |
| --- | --- | --- |
| POST | `/api/v1/entries` | validate + queue |
| GET | `/api/v1/entries?status=` | queue with Tally's result |
| POST | `/api/v1/entries/{id}/cancel` | allowed until Tally imports it |

Receipt/payment payload: `{"party": "...", "amount": 20000, "bank_ledger": "HDFC Bank", "bills": [{"bill": "INV-0001", "amount": 20000, "type": "Agst Ref"}]}`.

Journal payload: `{"lines": [{"ledger": "Rent", "amount": 5000, "is_debit": true}, {"ledger": "HDFC Bank", "amount": 5000}]}` — must balance.

## Reminders, visits, follow-ups, team

| Method | Path | Notes |
| --- | --- | --- |
| POST | `/api/v1/reminders` | `{party, channel: whatsapp\|email\|sms, message?, bank_details?}` → message + share links |
| GET | `/api/v1/reminders` | history |
| POST | `/api/v1/reminders/{id}/mark-sent` | after you actually send it |
| POST | `/api/v1/visits/checkin` | `{party, lat, lng, notes}` — one open visit per user |
| POST | `/api/v1/visits/{id}/checkout` | `{notes, lat, lng}` → minutes at customer |
| GET | `/api/v1/visits?from=&to=&mine=` | salesperson sees only their own |
| POST | `/api/v1/followups` | `{party, due_at, note, assigned_to?}` |
| GET | `/api/v1/followups?status=open` | |
| POST | `/api/v1/followups/{id}/done` | |
| GET | `/api/v1/team` | users with effective permissions |
| POST | `/api/v1/team` | create user (role in owner/manager/salesperson/auditor) |
| PATCH | `/api/v1/team/{id}` | name, role, active flag, password reset, permission overrides |

## Admin (owner only)

| Method | Path | Notes |
| --- | --- | --- |
| GET | `/api/v1/admin/companies` | all companies + last sync |
| POST | `/api/v1/admin/companies` | create + return a connector token once |
| POST | `/api/v1/admin/companies/{id}/rotate-token` | recover a lost connector |
| PATCH | `/api/v1/admin/companies/{id}` | display name, active flag, sync mode |
| GET | `/api/v1/admin/stats` | row counts and pending outbox |

## Connector endpoints

| Method | Path | Notes |
| --- | --- | --- |
| POST | `/connector/register` | `{tally_name, setup_key, gstin?, state?}` → `{company_id, token}`; re-registering rotates the token |
| POST | `/connector/sync` | `{entity, records[], watermark, full}` → `{accepted, skipped, watermark}` |
| GET | `/connector/cursors` | per-entity watermarks |
| GET | `/connector/outbox?limit=10` | pending app entries; marks them `sent` |
| POST | `/connector/outbox/{id}/result` | `{status: imported\|failed, tally_voucher_number?, error?}` |
| POST | `/connector/heartbeat` | connector health |
| GET | `/lan/ping` | LAN server only, no auth |

## Errors

`{"detail": "message"}` with 400/401/403/404/409/422. Validation errors from
FastAPI come back as a list; the app shows the first message.

## Permissions

| Permission | owner | manager | salesperson | auditor |
| --- | --- | --- | --- | --- |
| dashboard | ✓ | ✓ | ✓ | ✓ |
| reports / gst / daybook | ✓ | ✓ | — | ✓ |
| parties / ledger / stock | ✓ | ✓ | ✓ | ✓ |
| entries.create | ✓ | ✓ | ✓ | — |
| reminders | ✓ | ✓ | ✓ | — |
| visits / followups | ✓ | ✓ | ✓ | — |
| team.view | ✓ | ✓ | — | — |
| admin | ✓ | — | — | — |

Owners can widen or narrow any user with `permissions: {"allow": [...], "deny": [...]}`.
