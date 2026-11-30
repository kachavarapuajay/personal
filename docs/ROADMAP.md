# Roadmap

Ordered by what blocks real use, not by what is fun to build.

## 0.2 — close the reporting gaps

- Profit & Loss and Balance Sheet views, built on the existing ledger movement
  helper (group tree is already synced).
- Godown-wise stock report (godown is already captured per inventory line).
- Excel/PDF export for every analysis screen, generated server-side.
- Cost-centre and salesperson tagging on vouchers, plus the matching reports.

## 0.3 — make the phone independent

- Offline cache in the Flutter app: SQLite mirror + delta pull
  (`?since=`), so the app opens instantly and works on a weak connection.
- Push notifications (FCM) for new orders, overdue bills and low stock.
- Multi-company switcher in the app (backend already stores many companies).

## 0.4 — outbound messaging, done properly

- Reminder scheduler with per-party cadence and quiet hours.
- Email delivery over SMTP (config keys already exist).
- WhatsApp via a Business API provider, with the same template engine.
- Invoice PDF with your logo and GST fields, shared over WhatsApp/email.

## 0.5 — compliance

- GSTR-1 / 3B export in the GST portal's JSON shape, reconciled against Tally.
- e-invoice and e-way bill generation (IRP/GSTN credentials per company).

## Later

- iOS build from the same Flutter project.
- Multiple Tally companies per connector (one connector, many open companies).
- Attachment support on visits (photos of shelf, signed delivery notes).
- Audit log for every API write, exported for CA review.

## Explicitly out of scope

- Writing anything to Tally that Tally cannot reverse from its own UI.
- Holding GSTN/IRP credentials without the user's explicit per-company setup.
- A hosted SaaS run by this project — it is self-hosted by design.
