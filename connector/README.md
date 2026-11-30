# OpenTally Windows connector

A small tray application that sits next to Tally Prime on the office PC.

* pulls masters and vouchers out of Tally (XML over HTTP on port 9000)
* pushes them to your OpenTally backend, in batches, incrementally
* imports vouchers created on the phone back into Tally
* serves the LAN API (`:9100`) so the phone can work without a server
* shows its last sync in the tray menu

## Install

```powershell
cd connector
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

Python 3.11 or newer. Nothing else is required — no TDL, no ODBC driver.

## Configure

Double-click **Setup.exe** (or run `python -m opentally_connector setup`). The
wizard finds Tally Prime, lists the open companies, and authorises this PC with
your OpenTally email and password — the same login as the phone app. Choose
"This PC only (LAN)" if you do not want a server at all.

For scripted installs:

```powershell
python -m opentally_connector register --backend https://tally.example.com --setup-key <key>
python -m opentally_connector test-tally
python -m opentally_connector sync --full
python -m opentally_connector tray
```

Settings live in `%APPDATA%\OpenTally\connector.json`; the local cache is
`%APPDATA%\OpenTally\local.db`; the log is `%APPDATA%\OpenTally\connector.log`.

## Commands

| Command | What it does |
| --- | --- |
| `tray` | run in the system tray (default on Windows) |
| `settings` | open the settings window |
| `sync [--full]` | sync once, print per-entity counts |
| `serve-lan` | run only the LAN API |
| `import-outbox` | push queued app vouchers into Tally now |
| `test-tally` | check Tally is reachable and list open companies |
| `companies` | list companies with books-from and GSTIN |
| `status` | show the last sync result |
| `register` | exchange the setup key for a company token |

## Build a single exe

```powershell
powershell -ExecutionPolicy Bypass -File build\build.ps1
powershell -ExecutionPolicy Bypass -File build\install-task.ps1   # start at login
```

## LAN mode

The tray shows the address, e.g. `http://192.168.1.10:9100`. In the phone app
choose **Office LAN**, enter that address and the PIN from Settings. Both devices
must be on the same network, and Windows Firewall must allow inbound TCP 9100 on
the private network:

```powershell
New-NetFirewallRule -DisplayName "OpenTally LAN" -Direction Inbound `
  -Protocol TCP -LocalPort 9100 -Profile Private -Action Allow
```

The LAN API has no TLS — it is meant for a trusted office Wi-Fi. For anything
else, use server mode.

## Layout

```
opentally_connector/
  config.py          connector.json load/save, data dir, defaults
  tdl.py             Tally XML request builders (collections defined inline)
  tally_client.py    HTTP client, import result parsing
  normalize.py       Tally XML -> flat records
  sync.py            sync engine: fetch, store, push, outbox import
  voucher_import.py  build Tally import XML from an app entry
  lan.py             LAN FastAPI server (same /api/v1 routes as the backend)
  tray.py            tray icon, scheduler, Tk settings window
  cli.py             argparse entry point
```
