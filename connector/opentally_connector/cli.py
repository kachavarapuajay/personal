from __future__ import annotations

import argparse
import logging
import logging.handlers
import sys
from pathlib import Path

from .config import ConnectorConfig
from .sync import SyncEngine

log = logging.getLogger("opentally")


def setup_logging(config: ConnectorConfig, verbose: bool = False) -> None:
    Path(config.data_dir).mkdir(parents=True, exist_ok=True)
    level = logging.DEBUG if verbose else getattr(logging, config.log_level.upper(), logging.INFO)
    handlers: list[logging.Handler] = [
        logging.handlers.RotatingFileHandler(
            Path(config.data_dir) / "connector.log", maxBytes=2_000_000, backupCount=3, encoding="utf-8"
        )
    ]
    if sys.stdout.isatty():
        handlers.append(logging.StreamHandler())
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
        handlers=handlers,
        force=True,
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="opentally-connector", description="OpenTally connector for Tally Prime"
    )
    parser.add_argument("--config", help="path to connector.json", default=None)
    parser.add_argument("-v", "--verbose", action="store_true")
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("tray", help="run the tray app (default on Windows)")
    setup = sub.add_parser("setup", help="open the setup wizard (find Tally, authorise this PC)")
    setup.add_argument("--tray", action="store_true", help="start the tray app when setup succeeds")
    setup.add_argument("--lan", action="store_true",
                       help="configure LAN mode without opening a window")
    setup.add_argument("--pin", help="LAN PIN to use with --lan")
    setup.add_argument("--tally-company", help="Tally company name to sync")
    setup.add_argument("--prefer-lan", action="store_true",
                       help="open the wizard with 'This PC only (LAN)' preselected")
    sub.add_parser("settings", help="open the settings window")

    sync = sub.add_parser("sync", help="sync once")
    sync.add_argument("--full", action="store_true", help="re-pull everything")

    sub.add_parser("serve-lan", help="run only the LAN server")
    sub.add_parser("status", help="show last sync state")
    sub.add_parser("test-tally", help="check that Tally is reachable")
    sub.add_parser("companies", help="list companies open in Tally")
    sub.add_parser("import-outbox", help="push pending app vouchers into Tally")

    reg = sub.add_parser("register", help="register this connector with the backend")
    reg.add_argument("--backend", required=False, help="https://your-server.example")
    reg.add_argument("--setup-key", required=False)
    reg.add_argument("--tally-name", required=False, help="Tally company name (default: open company)")

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    config = ConnectorConfig.load(args.config)
    setup_logging(config, args.verbose)
    command = args.command or ("tray" if sys.platform.startswith("win") else "sync")

    if command == "tray":
        from .tray import run_tray

        run_tray(config)
        return 0

    if command == "setup":
        if getattr(args, "lan", False):
            from .setup_gui import configure_lan

            pin = args.pin or ""
            if len(pin) < 4:
                print("--pin needs at least 4 characters, e.g. --lan --pin 4821")
                return 2
            try:
                result = configure_lan(config, pin, args.tally_company)
            except Exception as exc:
                print(f"FAILED: {exc}")
                return 1
            print(f"LAN mode configured · company {result['company']} · "
                  f"{result['records']} records synced")
            print(f"Phone: http://<this-pc-ip>:{config.lan_port}  PIN {result['pin']}")
            if result["error"]:
                print(f"warning: {result['error']}")
            if args.tray:
                from .tray import run_tray

                run_tray(config)
            return 0

        from .setup_gui import run_setup_wizard

        if not run_setup_wizard(config, prefer_lan=getattr(args, "prefer_lan", False)):
            print("setup cancelled")
            return 1
        if args.tray:
            from .tray import run_tray

            run_tray(config)
        return 0

    if command == "settings":
        from .tray import open_settings_window

        open_settings_window(config)
        return 0

    engine = SyncEngine(config)

    if command == "sync":
        report = engine.run(full=args.full)
        for entity in report.entities:
            print(f"{entity.entity:<14} fetched={entity.fetched:<6} pushed={entity.pushed:<6} "
                  f"{'ERROR: ' + entity.error if entity.error else 'ok'}")
        if report.error:
            print(f"sync finished with errors: {report.error}")
            return 1
        print(f"sync ok · outbox imported={report.outbox_imported} failed={report.outbox_failed}")
        return 0

    if command == "serve-lan":
        from .lan import create_lan_app
        import uvicorn

        app = create_lan_app(config, engine.Session)
        print(f"LAN server on http://0.0.0.0:{config.lan_port} (PIN {config.lan_pin})")
        uvicorn.run(app, host=config.lan_host, port=config.lan_port, log_level="info")
        return 0

    if command == "status":
        state = engine.read_state()
        if not state:
            print("no sync has run yet")
            return 0
        for key, value in state.items():
            print(f"{key}: {value}")
        return 0

    if command == "test-tally":
        from .tally_client import TallyError

        try:
            info = engine.tally.test_connection()
            print(f"Tally reachable at {config.tally_url}")
            for name in info["companies"]:
                print(f"  - {name}")
            return 0
        except TallyError as exc:
            print(f"FAILED: {exc}")
            return 1

    if command == "companies":
        for company in engine.tally.list_companies():
            print(f"{company['name']}  |  books from {company['books_from']}  |  GSTIN {company['gstin']}")
        return 0

    if command == "import-outbox":
        imported, failed = engine.process_outbox()
        print(f"imported={imported} failed={failed}")
        return 0 if failed == 0 else 1

    if command == "register":
        from .api_client import BackendClient, BackendError
        from .tally_client import TallyError

        backend = args.backend or config.backend_url
        setup_key = args.setup_key or config.setup_key
        if not backend or not setup_key:
            print("--backend and --setup-key are required (or set them in the settings window)")
            return 2
        try:
            meta = engine.tally.fetch_companies_meta()
            tally_name = args.tally_name or (meta or {}).get("name") or config.tally_company
            if not tally_name:
                print("No company open in Tally and no --tally-name given")
                return 2
            result = BackendClient(backend, verify_tls=config.verify_tls).register(
                tally_name=tally_name, setup_key=setup_key,
                gstin=(meta or {}).get("gstin"), state=(meta or {}).get("state"),
            )
        except (BackendError, TallyError) as exc:
            print(f"FAILED: {exc}")
            return 1
        config.backend_url = backend
        config.setup_key = setup_key
        config.company_token = result["token"]
        config.company_id = result["company_id"]
        config.tally_company = tally_name
        path = config.save()
        print(f"registered '{result['display_name']}' as {result['company_id']}")
        print(f"token stored in {path}")
        return 0

    print(f"unknown command: {command}")
    return 2


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
