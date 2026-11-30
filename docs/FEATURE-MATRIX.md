# Feature matrix

Comparison with **Biz Analyst** (Khatabook), the commercial Tally mobile app this
project is modelled on. Biz Analyst's column reflects its publicly documented
feature list; OpenTally's column reflects what is in **this repository today**.

Legend: **Yes** = implemented and tested · **Partial** = works with a stated gap ·
**No** = not built.

## Dashboards and analysis

| Capability | Biz Analyst | OpenTally | Notes on the gap |
| --- | --- | --- | --- |
| Business dashboard (sales, purchase, receipt, payment, receivable, payable, cash/bank) | Yes | Yes | `/api/v1/dashboard` |
| Sales trend chart by month | Yes | Yes | Custom bar chart, no chart dependency |
| Top customers / top items | Yes | Yes | Top 5 on the dashboard, full lists in analysis |
| Sales analysis by customer, item, item group, customer group, month | Yes | Yes | `group_by` on `/api/v1/analysis` |
| Purchase analysis (same groupings) | Yes | Yes | |
| Cost-centre wise sales | Yes | No | Cost centre is not read from Tally yet |
| Salesperson-wise sales | Yes | Partial | Customer-group based grouping works; explicit salesperson field not mapped |
| Gross vs net sales | Yes | Partial | Amounts are voucher values; no separate gross/net split |

## Money in and out

| Capability | Biz Analyst | OpenTally | Notes on the gap |
| --- | --- | --- | --- |
| Receivables with ageing buckets (0-30/31-60/61-90/90+) | Yes | Yes | From bill-wise allocations, reconciled to ledger balance |
| Payables with ageing | Yes | Yes | |
| Open bill list per party | Yes | Yes | Bill name, date, days, amount |
| Average payment days, credit period | Yes | Yes | Credit period read from the ledger master |
| Reminder text with bill details + bank details | Yes | Yes | Generated server-side, one tap to copy/share |
| Send reminders over WhatsApp / SMS / Email | Yes | Partial | Opens the WhatsApp/email/SMS app with prefilled text; no WhatsApp Business API, no SMS gateway, no scheduler |
| Automated scheduled reminders | Yes | No | Needs a job runner and a paid messaging provider |
| Online payment collection (UPI, cards, wallets) | Yes | No | Would need a PSP integration |
| Automated invoice sharing | Yes | No | Voucher detail is viewable; PDF generation and auto-share are not built |

## Accounting reports

| Capability | Biz Analyst | OpenTally | Notes on the gap |
| --- | --- | --- | --- |
| Daybook with voucher filters | Yes | Yes | Voucher detail includes lines, items, bill refs |
| Ledger report with opening/closing and running balance | Yes | Yes | Derived from Tally's closing balance |
| Cash and bank balances | Yes | Yes | Ledgers under Cash-in-Hand / Bank Accounts |
| Expense analysis | Yes | Yes | Debit lines under expense groups |
| Profit & Loss statement | Yes | No | Ledger-level only; statement layout not built |
| Balance sheet | Yes | No | Same |
| GST summary (output vs input tax by month, B2B/B2C split) | Yes | Partial | Summary from tax ledgers; not a filing export (no GSTR-1/3B JSON) |
| Share reports as Excel / PDF | Yes | No | API returns JSON; export layer not built |

## Inventory

| Capability | Biz Analyst | OpenTally | Notes on the gap |
| --- | --- | --- | --- |
| Stock summary with value | Yes | Yes | |
| Low stock / reorder level | Yes | Yes | Flagged in the app; no push notification |
| Fast-moving and dead stock | Yes | Yes | 30-day window, configurable |
| Inactive items | Yes | Yes | |
| Godown / warehouse-wise stock | Yes | No | Godown is captured per line but no report uses it |
| Item price list, tax details | Yes | Partial | HSN and GST rate are stored; no price-list screen |

## Data entry from the phone

| Capability | Biz Analyst | OpenTally | Notes on the gap |
| --- | --- | --- | --- |
| Sales order, sales invoice | Yes | Yes | Queued in `outbox`, imported by the connector |
| Purchase order, purchase invoice | Yes | Yes | |
| Receipt, payment (with bank ledger) | Yes | Yes | Bill-wise allocation supported |
| Journal | Yes | Yes | Balance checked before queuing |
| Delivery note, receipt note | Yes | Yes | |
| Create ledger / create item | Yes | Yes | |
| Queue status and Tally's error text visible in the app | Yes | Yes | `/api/v1/entries` |
| e-invoice / e-way bill generation | Yes | No | Needs GSTN/IRP credentials |

## Sales team

| Capability | Biz Analyst | OpenTally | Notes on the gap |
| --- | --- | --- | --- |
| GPS check-in / check-out with duration and notes | Yes | Yes | Location is optional; never blocks a check-in |
| Visit history per customer | Yes | Yes | Shown in party 360 |
| Follow-up reminders | Yes | Partial | Create/list/complete; no push notification |
| Roles: owner, manager, salesperson, auditor | Yes | Yes | Plus per-user allow/deny overrides |
| Restrict which reports a salesperson sees | Yes | Yes | Permission checks on every endpoint |
| Team performance reports | Yes | Partial | Visits and sales per party; no leaderboard |

## Platform

| Capability | Biz Analyst | OpenTally | Notes on the gap |
| --- | --- | --- | --- |
| Android app | Yes | Yes | Flutter, Material 3 |
| iOS app | Yes | No | Same Flutter code would port; not built here |
| Multiple Tally companies | Yes | Partial | Backend stores many; the app signs into one at a time |
| Works with Tally closed | Yes | Yes | Server mode serves synced data |
| Works without internet (office Wi-Fi) | Yes | Yes | LAN mode, connector serves the API |
| Offline cache on the phone | Yes | No | App needs a reachable backend or connector |
| Self-hosted, no per-user fee | No | Yes | AGPL-3.0, your own server |
| Open source and forkable | No | Yes | This repository |

## Summary

OpenTally covers the read-heavy core — dashboards, receivables, stock, GST
summary, ledgers, daybook, party 360 — plus the write path (queued vouchers),
sales-team visits and role-based access, in both cloud and LAN deployments.

The honest gaps versus Biz Analyst are: statutory statement reports (P&L, balance
sheet), document export (Excel/PDF/e-invoice), outbound messaging automation,
online payment collection, godown-wise stock, iOS, and an offline cache.
