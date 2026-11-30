"""Windows tray application: runs the connector quietly and shows its status."""
from __future__ import annotations

import logging
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

from .config import ConnectorConfig
from .sync import SyncEngine

log = logging.getLogger(__name__)


def lan_ip() -> str:
    """Best-effort local IP so the phone knows what to connect to."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("8.8.8.8", 80))
            return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"


class Scheduler(threading.Thread):
    """Runs a sync every N seconds; also processes the outbox more often."""

    def __init__(self, engine: SyncEngine, config: ConnectorConfig):
        super().__init__(daemon=True, name="opentally-scheduler")
        self.engine = engine
        self.config = config
        self._mtime: float | None = None
        self._stop = threading.Event()
        self._wake = threading.Event()
        self._busy = threading.Lock()
        self.last_report = None

    def reconfigure(self, config: ConnectorConfig) -> None:
        """Pick up settings saved by the wizard (possibly in another process)."""
        self.config = config
        try:
            self.engine = SyncEngine(config)
        except Exception:
            log.exception("could not rebuild the sync engine")

    def _maybe_reload(self) -> None:
        try:
            mtime = self.config.config_path.stat().st_mtime
        except OSError:
            return
        if self._mtime is None:
            self._mtime = mtime
            return
        if mtime != self._mtime:
            self._mtime = mtime
            log.info("connector.json changed — reloading")
            self.reconfigure(ConnectorConfig.load())

    def run(self) -> None:
        if self.config.full_sync_on_start:
            self.sync(full=True)
        while not self._stop.is_set():
            self._maybe_reload()
            self.sync()
            self._wake.wait(self.config.sync_interval_seconds)
            self._wake.clear()

    def sync(self, full: bool = False) -> None:
        if not self._busy.acquire(blocking=False):
            return
        try:
            self.last_report = self.engine.run(full=full)
        except Exception:  # never let the scheduler thread die
            log.exception("unexpected sync failure")
        finally:
            self._busy.release()

    def sync_now(self, full: bool = False) -> None:
        threading.Thread(target=self.sync, kwargs={"full": full}, daemon=True).start()

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()


def _status_text(config: ConnectorConfig) -> str:
    state = {}
    path = Path(config.data_dir) / "state.json"
    if path.exists():
        import json

        try:
            state = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            state = {}
    if not config.is_configured():
        return "Not set up — right-click → Set up LAN mode…"
    if not state:
        return "Configured, not synced yet"
    when = (state.get("last_sync_at") or "")[:16].replace("T", " ")
    if state.get("last_sync_ok"):
        counts = state.get("last_counts") or {}
        total = sum(int(v or 0) for v in counts.values())
        return f"OK {when} · {total} records"
    return f"Error: {(state.get('last_error') or '')[:40]}"


def _icon_image():
    from PIL import Image, ImageDraw

    image = Image.new("RGB", (64, 64), (16, 24, 40))
    draw = ImageDraw.Draw(image)
    draw.rectangle((6, 6, 58, 58), outline=(56, 189, 248), width=4)
    draw.text((18, 22), "OT", fill=(248, 250, 252))
    return image


def _open_setup(config: ConnectorConfig, prefer_lan: bool = False) -> None:
    """Run the setup wizard in its own process (Tk must not share the tray loop)."""
    args = (
        [sys.executable, "setup"]
        if getattr(sys, "frozen", False)
        else [sys.executable, "-m", "opentally_connector", "setup"]
    )
    if prefer_lan:
        args.append("--prefer-lan")
    subprocess.Popen(args, close_fds=True)


def _open_settings(config: ConnectorConfig) -> None:
    """Open the settings window in its own process so Tk never shares the tray loop."""
    args = (
        [sys.executable, "settings"]
        if getattr(sys, "frozen", False)
        else [sys.executable, "-m", "opentally_connector", "settings"]
    )
    subprocess.Popen(args, close_fds=True)


def run_tray(config: ConnectorConfig) -> None:
    import pystray

    engine = SyncEngine(config)
    scheduler = Scheduler(engine, config)
    shutdown = threading.Event()

    def sync_now(icon, item):
        scheduler.sync_now()

    def sync_full(icon, item):
        scheduler.sync_now(full=True)

    def settings(icon, item):
        _open_settings(config)

    def setup(icon, item):
        _open_setup(config)

    def setup_lan(icon, item):
        _open_setup(config, prefer_lan=True)

    def open_lan(icon, item):
        webbrowser.open(f"http://{lan_ip()}:{config.lan_port}/lan/ping")

    def open_log(icon, item):
        path = Path(config.data_dir) / "connector.log"
        if path.exists():
            if sys.platform.startswith("win"):
                subprocess.Popen(["notepad.exe", str(path)])
            else:
                webbrowser.open(path.as_uri())

    def quit_app(icon, item):
        scheduler.stop()
        shutdown.set()
        icon.stop()

    menu = pystray.Menu(
        pystray.MenuItem(lambda item: _status_text(config), None, enabled=False),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Setup wizard…", setup),
        pystray.MenuItem("Set up LAN mode…", setup_lan),
        pystray.MenuItem("Sync now", sync_now, default=True),
        pystray.MenuItem("Full re-sync", sync_full),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Settings…", settings),
        pystray.MenuItem(f"LAN: http://{lan_ip()}:{config.lan_port}", open_lan),
        pystray.MenuItem("View log", open_log),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Quit", quit_app),
    )
    icon = pystray.Icon("opentally", _icon_image(), "OpenTally Connector", menu)

    # The icon goes up first: even if setup is dismissed or hidden behind another
    # window, the user still has something to click.
    try:
        icon.run_detached()
    except Exception as exc:  # no usable tray backend
        log.exception("could not start the tray icon")
        _fatal_dialog(f"OpenTally could not create its tray icon:\n{exc}")
        raise

    if not config.is_configured():
        from .setup_gui import run_setup_wizard

        log.info("no configuration yet — opening the setup wizard")
        try:
            run_setup_wizard(config)
        except Exception:
            log.exception("setup wizard failed")
        if not config.is_configured():
            log.warning("setup was not completed — right-click the tray icon to run it again")
        scheduler.reconfigure(config)

    scheduler.start()
    log.info("tray running")
    shutdown.wait()


def _fatal_dialog(message: str) -> None:
    """Last-resort message: a console-less build otherwise fails silently."""
    try:
        from . import setup_gui

        setup_gui._load_tk()
        root = setup_gui.tk.Tk()
        root.withdraw()
        setup_gui.messagebox.showerror("OpenTally Connector", message)
        root.destroy()
    except Exception:
        log.error("%s", message)


# ------------------------------------------------------------------ settings UI

def open_settings_window(config: ConnectorConfig) -> None:
    """Small Tk window — deliberately dependency-free."""
    import tkinter as tk
    from tkinter import messagebox, ttk

    root = tk.Tk()
    root.title("OpenTally Connector — Settings")
    root.geometry("560x520")
    root.resizable(False, False)

    pad = {"padx": 12, "pady": 6}
    frame = ttk.Frame(root)
    frame.pack(fill="both", expand=True, **pad)

    fields = {
        "tally_url": tk.StringVar(value=config.tally_url),
        "tally_company": tk.StringVar(value=config.tally_company),
        "backend_url": tk.StringVar(value=config.backend_url),
        "setup_key": tk.StringVar(value=config.setup_key),
        "lan_pin": tk.StringVar(value=config.lan_pin),
        "lan_port": tk.StringVar(value=str(config.lan_port)),
        "sync_interval_seconds": tk.StringVar(value=str(config.sync_interval_seconds)),
    }
    labels = [
        ("Tally Prime URL", "tally_url"),
        ("Tally company (blank = open company)", "tally_company"),
        ("Server URL (leave blank for LAN only)", "backend_url"),
        ("Setup key", "setup_key"),
        ("LAN PIN (phone uses this)", "lan_pin"),
        ("LAN port", "lan_port"),
        ("Sync every (seconds)", "sync_interval_seconds"),
    ]
    for row, (label, key) in enumerate(labels):
        ttk.Label(frame, text=label).grid(row=row, column=0, sticky="w", pady=4)
        entry = ttk.Entry(frame, textvariable=fields[key], width=42)
        if key == "setup_key":
            entry.configure(show="•")
        entry.grid(row=row, column=1, sticky="we", pady=4)
    frame.columnconfigure(1, weight=1)

    status = tk.StringVar(value=_status_text(config))
    ttk.Label(frame, textvariable=status, foreground="#0f766e").grid(
        row=len(labels), column=0, columnspan=2, sticky="w", pady=(10, 2)
    )

    def apply_to_config() -> None:
        config.tally_url = fields["tally_url"].get().strip()
        config.tally_company = fields["tally_company"].get().strip()
        config.backend_url = fields["backend_url"].get().strip()
        config.setup_key = fields["setup_key"].get().strip()
        config.lan_pin = fields["lan_pin"].get().strip()
        config.lan_port = int(fields["lan_port"].get() or 9100)
        config.sync_interval_seconds = int(fields["sync_interval_seconds"].get() or 300)

    def test_tally() -> None:
        from .tally_client import TallyClient, TallyError

        apply_to_config()
        try:
            info = TallyClient(config.tally_url, config.tally_timeout).test_connection()
            names = ", ".join(info["companies"]) or "(none open)"
            messagebox.showinfo("Tally", f"Connected.\nCompanies: {names}")
        except TallyError as exc:
            messagebox.showerror("Tally", str(exc))

    def register() -> None:
        from .api_client import BackendClient, BackendError
        from .tally_client import TallyClient, TallyError

        apply_to_config()
        if not config.backend_url or not config.setup_key:
            messagebox.showerror("Register", "Server URL and setup key are required")
            return
        try:
            meta = TallyClient(config.tally_url, config.tally_timeout, config.tally_company or None).fetch_companies_meta()
            if not meta:
                messagebox.showerror("Register", "No company open in Tally")
                return
            client = BackendClient(config.backend_url, verify_tls=config.verify_tls)
            result = client.register(
                tally_name=meta["name"], setup_key=config.setup_key,
                gstin=meta.get("gstin"), state=meta.get("state"),
            )
            config.company_token = result["token"]
            config.company_id = result["company_id"]
            config.save()
            status.set(f"Registered {result['display_name']}")
            messagebox.showinfo("Register", "Connector registered. You can sync now.")
        except (BackendError, TallyError) as exc:
            messagebox.showerror("Register", str(exc))

    def save() -> None:
        apply_to_config()
        path = config.save()
        status.set(f"Saved to {path}")

    buttons = ttk.Frame(frame)
    buttons.grid(row=len(labels) + 1, column=0, columnspan=2, sticky="we", pady=14)
    ttk.Button(buttons, text="Test Tally", command=test_tally).pack(side="left", padx=4)
    ttk.Button(buttons, text="Register with server", command=register).pack(side="left", padx=4)
    ttk.Button(buttons, text="Save", command=save).pack(side="left", padx=4)
    ttk.Button(buttons, text="Close", command=root.destroy).pack(side="right", padx=4)

    hint = (
        f"Phone (same Wi-Fi) → http://{lan_ip()}:{config.lan_port}  ·  PIN {config.lan_pin}\n"
        "In Tally: F1 → Settings → Advanced Configuration → TallyPrime acts as Server, port 9000."
    )
    ttk.Label(frame, text=hint, foreground="#475569", justify="left").grid(
        row=len(labels) + 2, column=0, columnspan=2, sticky="w"
    )
    root.mainloop()
