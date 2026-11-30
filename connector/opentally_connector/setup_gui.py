"""First-run setup wizard.

One window, no command line: find Tally, authorise this PC with the same email
and password you use in the phone app, sync once, done. LAN-only installs skip
the server entirely.
"""
from __future__ import annotations

import logging
import random
import sys
import threading

from .config import DEFAULT_LAN_PIN, ConnectorConfig

# Tk is imported on demand: the CLI and the tray must work on machines (and CI
# images) that have no display libraries installed.
tk = ttk = messagebox = None


def _load_tk() -> None:
    global tk, ttk, messagebox
    if tk is not None:
        return
    import tkinter as _tk
    from tkinter import messagebox as _mb
    from tkinter import ttk as _ttk

    # Assign one by one: a swapped tuple here silently binds ttk to the
    # messagebox module and every widget call fails with AttributeError.
    tk = _tk
    ttk = _ttk
    messagebox = _mb

log = logging.getLogger(__name__)

TALLY_PORTS = (9000, 9999, 8000)


# --------------------------------------------------------------------- probes

_LAST_ERROR = ""


def detect_tally(timeout: int = 8) -> tuple[str | None, list[dict]]:
    """Look for Tally Prime on the usual ports. Returns (url, companies)."""
    from .tally_client import TallyClient, TallyError

    global _LAST_ERROR
    _LAST_ERROR = ""
    for port in TALLY_PORTS:
        url = f"http://127.0.0.1:{port}"
        try:
            companies = TallyClient(url, timeout).list_companies()
        except (TallyError, OSError) as exc:
            _LAST_ERROR = str(exc)[:200]
            continue
        if companies:
            return url, companies
        _LAST_ERROR = "the gateway answered but no company was open"
    return None, []


def last_detect_error() -> str:
    return _LAST_ERROR


def _set_autostart(enabled: bool) -> None:
    if not sys.platform.startswith("win"):
        return
    import winreg

    key = r"Software\Microsoft\Windows\CurrentVersion\Run"
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key, 0, winreg.KEY_SET_VALUE) as handle:
        if enabled:
            winreg.SetValueEx(handle, "OpenTallyConnector", 0, winreg.REG_SZ,
                              f'"{sys.executable}" tray')
        else:
            try:
                winreg.DeleteValue(handle, "OpenTallyConnector")
            except FileNotFoundError:
                pass


# --------------------------------------------------------------------- wizard

class SetupWizard:
    def __init__(self, config: ConnectorConfig, start_tray: bool = True,
                 prefer_lan: bool = False):
        _load_tk()
        self.config = config
        self.start_tray = start_tray
        self.prefer_lan = prefer_lan
        self.ok = False
        self.tally_url: str | None = None
        self.companies: list[dict] = []

        self.root = tk.Tk()
        self.root.title("OpenTally Connector — Setup")
        # Fit the window to the real screen: at 125-150% display scaling a fixed
        # 620 px window runs past the bottom of a laptop screen and hides the
        # lower controls (this is what hid the LAN option).
        # winfo_screenheight() is in physical pixels but geometry() is in scaled
        # units, so divide by the display scale (125% / 150% is common) before
        # deciding the height — otherwise the window still runs off the screen.
        try:
            scale = self.root.winfo_fpixels("1i") / 96.0
        except tk.TclError:
            scale = 1.0
        scale = scale if scale >= 1.0 else 1.0
        usable_h = self.root.winfo_screenheight() / scale - 90   # taskbar + title bar
        height = int(max(460, min(660, usable_h)))
        self.root.geometry(f"600x{height}")
        self.root.minsize(520, 420)
        self.root.resizable(True, True)
        try:
            self.root.iconname("OpenTally")
        except tk.TclError:
            pass

        self._build()
        self.root.protocol("WM_DELETE_WINDOW", self._cancel)
        self._bring_to_front()
        self.root.after(150, self._detect)

    def _bring_to_front(self) -> None:
        """A Tk window started from a console-less exe opens behind everything."""
        try:
            self.root.deiconify()
            self.root.lift()
            self.root.attributes("-topmost", True)
            self.root.after(700, self._release_topmost)
            self.root.focus_force()
        except tk.TclError:
            pass

    def _release_topmost(self) -> None:
        try:
            self.root.attributes("-topmost", False)
            self.root.lift()
            self.root.focus_force()
        except tk.TclError:
            pass

    # ------------------------------------------------------------------ ui
    def _build(self) -> None:
        # The footer is packed first so the buttons keep their space even when the
        # body is taller than the window; the body itself scrolls.
        footer = ttk.Frame(self.root, padding=(18, 10))
        footer.pack(side="bottom", fill="x")
        self.progress = ttk.Progressbar(footer, mode="indeterminate")
        self.progress.pack(fill="x", pady=(0, 6))
        self.status = tk.StringVar(value="")
        ttk.Label(footer, textvariable=self.status, foreground="#0f766e",
                  wraplength=520, justify="left").pack(anchor="w")
        buttons = ttk.Frame(footer)
        buttons.pack(fill="x", pady=(10, 0))
        self.connect_button = ttk.Button(buttons, text="Connect and finish",
                                         command=self._connect)
        self.connect_button.pack(side="right")
        ttk.Button(buttons, text="Cancel", command=self._cancel).pack(side="right", padx=8)

        shell = ttk.Frame(self.root)
        shell.pack(fill="both", expand=True)
        canvas = tk.Canvas(shell, highlightthickness=0, borderwidth=0)
        scroll = ttk.Scrollbar(shell, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        outer = ttk.Frame(canvas, padding=18)
        window = canvas.create_window((0, 0), window=outer, anchor="nw")
        outer.bind("<Configure>",
                   lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>",
                    lambda e: canvas.itemconfigure(window, width=e.width))
        canvas.bind_all("<MouseWheel>",
                        lambda e: canvas.yview_scroll(int(-e.delta / 120), "units"))

        ttk.Label(outer, text="Connect this PC to OpenTally",
                  font=("Segoe UI", 15, "bold")).pack(anchor="w")
        ttk.Label(outer, foreground="#475569", wraplength=500, justify="left",
                  text="Two steps: find Tally Prime on this computer, then choose where "
                       "your phone should read the data from.").pack(anchor="w", pady=(2, 14))

        # --- step 1: Tally
        tally = ttk.LabelFrame(outer, text=" 1. Tally Prime ", padding=12)
        tally.pack(fill="x")
        self.tally_status = tk.StringVar(value="Looking for Tally Prime…")
        self.tally_label = ttk.Label(tally, textvariable=self.tally_status, wraplength=460,
                                     justify="left")
        self.tally_label.pack(anchor="w")

        row = ttk.Frame(tally)
        row.pack(fill="x", pady=(8, 0))
        ttk.Label(row, text="Company").pack(side="left")
        # editable: if Tally does not list the company, the name can be typed
        self.company_box = ttk.Combobox(row, state="normal", width=38)
        self.company_box.pack(side="left", padx=8, fill="x", expand=True)
        ttk.Button(row, text="Detect again", command=self._detect).pack(side="right")

        # --- step 2: destination
        dest = ttk.LabelFrame(outer, text=" 2. Where should the data go?  (choose one) ", padding=12)
        dest.pack(fill="x", pady=12)

        self.mode = tk.StringVar(value="lan" if self.prefer_lan else "server")
        ttk.Radiobutton(dest, text="My OpenTally server  (works from anywhere, even when Tally is off)",
                        value="server", variable=self.mode, command=self._toggle_mode
                        ).pack(anchor="w")

        self.server_frame = ttk.Frame(dest, padding=(20, 6, 0, 0))
        self.server_frame.pack(fill="x")
        self.server_url = tk.StringVar(value=self.config.backend_url or "https://")
        self.email = tk.StringVar()
        self.password = tk.StringVar()
        for label, var, secret in (
            ("Server address", self.server_url, False),
            ("Email (your app login)", self.email, False),
            ("Password", self.password, True),
        ):
            line = ttk.Frame(self.server_frame)
            line.pack(fill="x", pady=3)
            ttk.Label(line, text=label, width=20).pack(side="left")
            ttk.Entry(line, textvariable=var, show="•" if secret else "").pack(
                side="left", fill="x", expand=True)

        ttk.Radiobutton(dest, text="This PC only (LAN)  — no server, phone connects over Wi-Fi",
                        value="lan", variable=self.mode, command=self._toggle_mode
                        ).pack(anchor="w", pady=(10, 0))

        self.lan_frame = ttk.Frame(dest, padding=(20, 6, 0, 0))
        self.lan_frame.pack(fill="x")  # without this the PIN row never appears
        self.pin = tk.StringVar(
            value=self.config.lan_pin if self.config.lan_pin != DEFAULT_LAN_PIN
            else f"{random.randint(1000, 9999)}"
        )
        line = ttk.Frame(self.lan_frame)
        line.pack(fill="x", pady=3)
        ttk.Label(line, text="PIN for the phone", width=20).pack(side="left")
        # Deliberately not masked: the user has to type this on the phone.
        self.pin_entry = ttk.Entry(line, textvariable=self.pin, width=14)
        self.pin_entry.pack(side="left")
        ttk.Label(
            self.lan_frame,
            text="4 or more digits · the phone asks for this when you choose “Office LAN”",
            foreground="#64748b", wraplength=430, justify="left",
        ).pack(anchor="w", pady=(2, 0))

        # --- options
        options = ttk.Frame(outer)
        options.pack(fill="x")
        self.autostart = tk.BooleanVar(value=True)
        ttk.Checkbutton(options, text="Start the connector automatically when I sign in",
                        variable=self.autostart).pack(anchor="w")

        self._toggle_mode()

    def _toggle_mode(self) -> None:
        server = self.mode.get() == "server"
        state_server = "normal" if server else "disabled"
        for child in self.server_frame.winfo_children():
            for sub in child.winfo_children():
                if isinstance(sub, ttk.Entry):
                    sub.configure(state=state_server)
        state_lan = "normal" if not server else "disabled"
        for child in self.lan_frame.winfo_children():
            for sub in child.winfo_children():
                if isinstance(sub, ttk.Entry):
                    sub.configure(state=state_lan)

    def _busy(self, busy: bool, message: str = "") -> None:
        self.status.set(message)
        if busy:
            self.progress.start(12)
            self.connect_button.configure(state="disabled")
        else:
            self.progress.stop()
            self.connect_button.configure(state="normal")

    # ------------------------------------------------------------------ work
    def _detect(self) -> None:
        self.tally_status.set("Looking for Tally Prime on ports 9000 / 9999 / 8000…")

        def work() -> None:
            url, companies = detect_tally()
            self.root.after(0, lambda: self._detected(url, companies))

        threading.Thread(target=work, daemon=True).start()

    def _detected(self, url: str | None, companies: list[dict]) -> None:
        if not url:
            detail = last_detect_error()
            self.tally_status.set(
                "Tally Prime not found"
                + (f" — {detail}" if detail else "")
                + ".\nOpen Tally, load your company, then enable F1 → Settings → "
                "Advanced Configuration → TallyPrime acts as Server (port 9000).\n"
                "You can also type the company name below and press Connect."
            )
            return
        self.tally_url, self.companies = url, companies
        names = [c["name"] for c in companies]
        self.company_box.configure(values=names)
        if names:
            self.company_box.set(self.config.tally_company if self.config.tally_company in names
                                 else names[0])
        gstin = companies[0].get("gstin") or "no GSTIN"
        self.tally_status.set(f"Tally Prime found at {url} · {len(names)} company(ies) · {gstin}")

    def _connect(self) -> None:
        company = self.company_box.get().strip()
        if not company:
            messagebox.showwarning("Tally", "Pick the company to sync first.")
            return
        server = self.mode.get() == "server"
        if server:
            url = self.server_url.get().strip().rstrip("/")
            if not url.startswith("http"):
                messagebox.showwarning("Server", "Enter the server address, e.g. https://tally.example.com")
                return
            if not self.email.get().strip() or not self.password.get():
                messagebox.showwarning("Server", "Enter the email and password you use in the app.")
                return
        else:
            if len(self.pin.get().strip()) < 4:
                messagebox.showwarning("PIN", "Choose a PIN of at least 4 characters for the phone.")
                return

        self._busy(True, "Authorising this PC…")
        threading.Thread(target=self._run_connect, daemon=True).start()

    def _run_connect(self) -> None:
        from .api_client import BackendClient, BackendError
        from .sync import SyncEngine

        cfg = self.config
        try:
            company = self.company_box.get().strip()
            meta = next((c for c in self.companies if c["name"] == company), {})
            cfg.tally_company = company
            if self.tally_url:
                cfg.tally_url = self.tally_url

            if self.mode.get() == "server":
                backend = BackendClient(self.server_url.get().strip().rstrip("/"),
                                        verify_tls=cfg.verify_tls)
                access = backend.login(self.email.get().strip(), self.password.get())
                info = backend.mint_token(access, company, meta.get("gstin"), meta.get("state"))
                cfg.backend_url = backend.base_url
                cfg.company_token = info["token"]
                cfg.company_id = info["company_id"]
                cfg.lan_enabled = True
            else:
                cfg.backend_url = ""
                cfg.company_token = ""
                cfg.company_id = ""
                cfg.lan_pin = self.pin.get().strip()
                cfg.lan_enabled = True

            cfg.save()
            self.root.after(0, lambda: self.status.set("Authorised. Running the first sync…"))

            report = SyncEngine(cfg).run(full=True)
            if report.error:
                raise RuntimeError(report.error)
            totals = sum(e.pushed or e.stored for e in report.entities)

            _set_autostart(self.autostart.get())
            self.ok = True
            self.root.after(0, lambda: self._finished(totals))
        except BackendError as exc:
            self.root.after(0, lambda: self._failed(f"Server said: {exc}"))
        except Exception as exc:  # network, Tally, disk — show it, do not vanish
            log.exception("setup failed")
            self.root.after(0, lambda: self._failed(str(exc)))

    def _close_window(self) -> None:
        """Drop the Tk variables while the interpreter is still alive.

        If they are collected after destroy() their __del__ runs against a dead
        Tcl interpreter and Python prints
        "RuntimeError: main thread is not in main loop" to the console.
        """
        import gc

        for name in (
            "tally_status", "company_box", "mode", "server_url", "email",
            "password", "pin", "autostart", "status",
        ):
            setattr(self, name, None)
        gc.collect()  # Variable.__del__ runs here, with a live interpreter
        try:
            self.root.destroy()
        finally:
            self.root = None

    def _finished(self, records: int) -> None:
        self.ok = True  # the single place that marks setup as complete
        self._busy(False, f"Done — {records} records synced.")
        message = (
            f"OpenTally Connector is ready.\n\n{records} records synced from "
            f"{self.company_box.get()}.\n\n"
        )
        if self.mode.get() == "server":
            message += "Your phone can sign in to the same server with the same email."
        else:
            message += ("On the phone choose “Office LAN” and use this PC's address "
                        f"with PIN {self.pin.get().strip()}.")
        messagebox.showinfo("OpenTally Connector", message)
        self._close_window()

    def _failed(self, message: str) -> None:
        self._busy(False, f"Could not finish: {message}")
        messagebox.showerror("Setup", message)

    def _cancel(self) -> None:
        self.ok = False
        self._close_window()

    def run(self) -> bool:
        self.root.mainloop()
        return self.ok


def run_setup_wizard(config: ConnectorConfig, start_tray: bool = True,
                     prefer_lan: bool = False) -> bool:
    """Show the wizard. Returns True when the connector is ready to run."""
    try:
        _load_tk()
    except Exception as exc:  # no Tk on this build
        raise RuntimeError(
            "The setup window needs Tk, which this Python build does not have. "
            "Use `opentally_connector setup --lan --pin 4821` instead."
        ) from exc
    wizard = SetupWizard(config, start_tray=start_tray, prefer_lan=prefer_lan)
    return wizard.run()


def configure_lan(config: ConnectorConfig, pin: str, tally_company: str | None = None) -> dict:
    """Configure LAN mode without opening a window (for a clipped GUI or scripts)."""
    if len(pin) < 4:
        raise ValueError("the PIN needs at least 4 characters")
    config.backend_url = ""
    config.company_token = ""
    config.company_id = ""
    config.lan_enabled = True
    config.lan_pin = pin
    if tally_company:
        config.tally_company = tally_company
    config.save()

    from .sync import SyncEngine

    report = SyncEngine(config).run(full=True)
    return {
        "pin": pin,
        "company": config.tally_company,
        "records": sum(e.pushed or e.stored for e in report.entities),
        "error": report.error,
    }


def main() -> int:
    """Entry point for `python -m opentally_connector setup` / the tray's Setup item."""
    from .config import ConnectorConfig as _C

    cfg = _C.load()
    return 0 if run_setup_wizard(cfg) else 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
