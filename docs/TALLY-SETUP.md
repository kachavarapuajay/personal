# Connecting Tally Prime

The connector reads Tally through its built-in XML/HTTP gateway. You do not need
TDL files, ODBC drivers, or a Tally licence add-on.

## 1. Enable the HTTP gateway

**Tally Prime 4.x and later**

1. Open Tally Prime and load the company you want to sync
   (**Company → Select** — the company must be *open*, not just available).
2. Press **F1** (Help) → **Settings** → **Advanced Configuration**.
3. Set **TallyPrime acts as** → **Server** (or **Both**).
4. Set **Port** → `9000`.
5. Accept, and keep Tally Prime running.

**Tally Prime 3.x and earlier / Tally ERP 9**

Use **F1 → Settings → Connectivity** (ERP 9) or **Exchange → Data
Synchronization** (older Prime) and set the same two values: act as *Server*,
port `9000`.

## 2. Check it answers

PowerShell:

```powershell
$body = @'
<ENVELOPE><HEADER><VERSION>1</VERSION><TALLYREQUEST>Export</TALLYREQUEST>
<TYPE>Collection</TYPE><ID>List of Companies</ID></HEADER>
<BODY><DESC><STATICVARIABLES><SVEXPORTFORMAT>$$SysName:XML</SVEXPORTFORMAT>
</STATICVARIABLES><TDL><TDLMESSAGE><COLLECTION NAME="List of Companies" ISMODIFY="No">
<TYPE>Company</TYPE><FETCH>NAME</FETCH></COLLECTION></TDLMESSAGE></TDL></DESC></BODY></ENVELOPE>
'@
Invoke-WebRequest -Uri http://localhost:9000 -Method POST -Body $body -ContentType "text/xml"
```

Or let the connector do it:

```powershell
python -m opentally_connector test-tally
python -m opentally_connector companies
```

If you get an empty response, a company is not open. If you get a connection
refused, the gateway is off or another process owns port 9000.

## 3. Register the connector

```powershell
python -m opentally_connector register --backend https://tally.example.com --setup-key <SETUP_KEY>
```

The setup key is `OPENTALLY_SETUP_KEY` in the backend `.env`. Registration
returns a per-company token, stored in
`%APPDATA%\OpenTally\connector.json`. Re-running `register` **rotates** the
token — that is the recovery path if a PC is replaced.

## 4. First sync

```powershell
python -m opentally_connector sync --full
```

Expect a line per entity:

```
ledger_groups  fetched=38     pushed=38     ok
ledgers        fetched=412    pushed=412    ok
stock_groups   fetched=9      pushed=9      ok
stock_items    fetched=268    pushed=268    ok
vouchers       fetched=1840   pushed=1840   ok
sync ok · outbox imported=0 failed=0
```

Then run it from the tray: `python -m opentally_connector tray`. It syncs every
`sync_interval_seconds` (default 300) and shows the last result in the menu.

## What gets read

| Tally object | Fields |
| --- | --- |
| Company | name, GSTIN, state, books-from |
| Group | name, parent, GUID |
| Ledger | name, parent, GUID, GSTIN, phone, mobile, email, contact, state, opening/closing balance, bill-wise flag, credit period, ALTERID |
| Stock group | name, parent, GUID |
| Stock item | name, parent, category, base unit, opening/closing qty and value, reorder level, HSN, ALTERID |
| Voucher | date, type, number, reference, party, narration, amount, GUID, ALTERID, place of supply, cancelled/optional flags, ledger entries, inventory entries, bill allocations |

Tally ignores fields a company does not have (for example `PARTYGSTIN` on a
non-GST company), so the same request works everywhere.

## What gets written

Only what the app queued, and only these:

* Vouchers: Sales Order, Sales, Purchase Order, Purchase, Receipt, Payment,
  Journal, Delivery Note, Receipt Note.
* Masters: new Ledger, new Stock Item.

Requirements for a successful import:

* The **voucher type** must exist in Tally with the same name (or rename it in
  `connector/opentally_connector/voucher_import.py`).
* The **party ledger**, **item names**, **bank/cash ledger** and **tax ledgers**
  must exist. Otherwise Tally returns a `LINEERROR` and the app shows it verbatim.
* Voucher numbering: if you send a `number`, Tally uses it. Leave it out to let
  Tally apply its own numbering.

## Ports and firewall

| Port | Direction | Who needs it |
| --- | --- | --- |
| 9000 | localhost only | connector → Tally (never expose this to the internet) |
| 9100 | LAN only | phone → connector, in LAN mode |
| 443 | internet | connector → backend, phone → backend |

Keep Tally bound to localhost. If you must reach Tally from another machine,
restrict it with Windows Firewall to the connector's IP.

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| `Cannot reach Tally at http://127.0.0.1:9000` | Tally closed, gateway off, or wrong port |
| `Tally returned an empty response (is a company loaded?)` | No company open — Company → Select |
| Empty ledger list | Company name mismatch: set `tally_company` exactly as Tally shows it |
| Import fails with `Voucher type 'Sales' does not exist` | Create that voucher type in Tally, or map it in `voucher_import.py` |
| Import fails with `Ledger 'X' does not exist` | Create the ledger in Tally first, or use the app's "New ledger" entry |
| Sync slow on large data | Raise `sync_window_days` only if needed; vouchers dominate the volume |
| Duplicate vouchers | Check you are not running two connectors with different tokens against the same company |
