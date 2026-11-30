# Contributing

Thanks for wanting to help. OpenTally is meant to be a community-owned Tally
integration, so small, well-tested pull requests are the best way in.

## Ground rules

* **Never write to a customer's Tally without a queue.** Every write goes through
  `OutboxEntry` so a human can see what happened and Tally stays authoritative.
* **No fabricated numbers.** Reports are computed from synced data; if a figure
  cannot be derived correctly, return `null`/omit it instead of guessing.
* **Keep `opentally_core` framework-free.** It is imported by both the backend
  and the connector's LAN server.

## Setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e packages/opentally_core
pip install -r backend/requirements.txt -r connector/requirements.txt
make test
```

## Pull requests

1. Add a test that fails before your change and passes after it.
2. Keep the diff focused; one behaviour per PR.
3. Update `docs/FEATURE-MATRIX.md` if you move a feature from *partial* to *done*.
4. Run `make test` and paste the summary in the PR description.

## Good first issues

* P&L and balance-sheet statement views on top of `ledger_report`.
* Godown-wise stock report (data is already captured on voucher lines).
* Excel/PDF export for the analysis screens.
* Offline cache in the Flutter app (SQLite + sync cursor).
* Docker healthcheck and automated Postgres backups.
