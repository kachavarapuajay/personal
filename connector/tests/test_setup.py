"""The setup path: config detection, owner-login authorisation, Tally probing."""
import pytest

from opentally_connector import setup_gui
from opentally_connector.api_client import BackendClient
from opentally_connector.config import DEFAULT_LAN_PIN, ConnectorConfig


def test_unconfigured_by_default(tmp_path):
    cfg = ConnectorConfig()
    cfg.data_dir = str(tmp_path)
    assert cfg.lan_pin == DEFAULT_LAN_PIN
    assert cfg.is_configured() is False


def test_server_token_configures(tmp_path):
    cfg = ConnectorConfig()
    cfg.data_dir = str(tmp_path)
    cfg.backend_url = "https://tally.example.com"
    cfg.company_token = "abc"
    assert cfg.is_configured() is True


def test_custom_lan_pin_configures(tmp_path):
    cfg = ConnectorConfig()
    cfg.data_dir = str(tmp_path)
    cfg.lan_pin = "8642"
    assert cfg.is_configured() is True


def test_login_then_mint_token_uses_bearer(monkeypatch):
    seen = {}

    def fake_request(self, method, path, *, retries=3, headers=None, **kwargs):
        seen["path"] = path
        seen["headers"] = headers or {}
        seen["json"] = kwargs.get("json")
        if path.endswith("/auth/login"):
            return {"access_token": "access-123"}
        return {"company_id": "c1", "token": "company-token", "display_name": "Acme"}

    monkeypatch.setattr(BackendClient, "_request", fake_request)
    client = BackendClient("http://server.test")

    access = client.login("owner@example.com", "secret")
    assert access == "access-123"
    assert seen["json"] == {"email": "owner@example.com", "password": "secret"}

    info = client.mint_token(access, "Acme Traders", gstin="27AABC", state="Maharashtra")
    assert info["token"] == "company-token"
    assert seen["path"] == "/connector/token"
    assert seen["headers"]["Authorization"] == "Bearer access-123"
    assert seen["json"]["tally_name"] == "Acme Traders"


def test_detect_tally_reports_nothing_when_closed(monkeypatch):
    from opentally_connector.tally_client import TallyError

    class Dead:
        def __init__(self, *a, **k):
            pass

        def list_companies(self):
            raise TallyError("connection refused")

    monkeypatch.setattr("opentally_connector.tally_client.TallyClient", Dead)
    url, companies = setup_gui.detect_tally(timeout=1)
    assert url is None and companies == []


def test_detect_tally_finds_a_company(monkeypatch):
    class Alive:
        def __init__(self, url, timeout=5):
            self.url = url

        def list_companies(self):
            if "9000" in self.url:
                return [{"name": "Acme Traders", "gstin": "27AABC", "state": "Maharashtra"}]
            return []

    monkeypatch.setattr("opentally_connector.tally_client.TallyClient", Alive)
    url, companies = setup_gui.detect_tally(timeout=1)
    assert url == "http://127.0.0.1:9000"
    assert companies[0]["name"] == "Acme Traders"


def test_wizard_entry_point_exists():
    assert callable(setup_gui.run_setup_wizard)


def test_headless_lan_configuration(monkeypatch, tmp_path):
    """`setup --lan --pin` must work without any window (clipped GUI, scripts)."""
    import xml.etree.ElementTree as ET

    from opentally_connector import sync as sync_mod

    class FakeTally:
        company = "Acme Traders"

        def fetch_companies_meta(self):
            return {"name": "Acme Traders", "gstin": "27AABC", "state": "Maharashtra"}

        def fetch_ledger_groups(self):
            return ET.fromstring("<ENVELOPE><GROUP NAME='Sundry Debtors'>"
                                 "<PARENT>Assets</PARENT></GROUP></ENVELOPE>")

        def fetch_ledgers(self, *a, **k):
            return ET.fromstring("<ENVELOPE></ENVELOPE>")

        def fetch_stock_groups(self):
            return ET.fromstring("<ENVELOPE></ENVELOPE>")

        def fetch_stock_items(self, *a, **k):
            return ET.fromstring("<ENVELOPE></ENVELOPE>")

        def fetch_vouchers(self, *a, **k):
            return ET.fromstring("<ENVELOPE></ENVELOPE>")

    original = sync_mod.SyncEngine.__init__

    def patched(self, config, tally=None, backend=None, on_event=None):
        original(self, config, tally=FakeTally(), backend=None, on_event=on_event)

    monkeypatch.setattr(sync_mod.SyncEngine, "__init__", patched)

    cfg = ConnectorConfig()
    cfg.data_dir = str(tmp_path)
    result = setup_gui.configure_lan(cfg, "4821")

    assert result["error"] is None
    assert result["pin"] == "4821"
    assert result["company"] == "Acme Traders"

    reloaded = ConnectorConfig.load(str(tmp_path / "connector.json"))
    assert reloaded.lan_pin == "4821"
    assert reloaded.backend_url == ""
    assert reloaded.is_configured() is True


def test_headless_lan_rejects_short_pin(tmp_path):
    cfg = ConnectorConfig()
    cfg.data_dir = str(tmp_path)
    with pytest.raises(ValueError):
        setup_gui.configure_lan(cfg, "12")


def test_tray_icon_starts_before_the_wizard(monkeypatch, tmp_path):
    """The icon must exist first, so a hidden/dismissed wizard never leaves
    the user with nothing to click."""
    import sys
    import types

    from opentally_connector import tray as tray_mod

    calls = []

    class FakeMenu:
        SEPARATOR = object()

        def __init__(self, *items):
            pass

    class FakeIcon:
        def __init__(self, *a, **k):
            pass

        def run_detached(self):
            calls.append("icon")

        def stop(self):
            pass

    monkeypatch.setitem(sys.modules, "pystray", types.SimpleNamespace(
        Icon=FakeIcon, Menu=FakeMenu, MenuItem=lambda *a, **k: None))
    monkeypatch.setattr(tray_mod, "SyncEngine", lambda cfg: object())
    monkeypatch.setattr(tray_mod, "Scheduler", lambda engine, cfg: types.SimpleNamespace(
        start=lambda: calls.append("scheduler"),
        stop=lambda: None,
        sync_now=lambda **k: None,
        reconfigure=lambda c: None,
    ))
    monkeypatch.setattr(tray_mod, "_icon_image", lambda: None)
    monkeypatch.setattr(tray_mod, "lan_ip", lambda: "127.0.0.1")

    class FakeEvent:
        def set(self):
            pass

        def wait(self, timeout=None):
            return True

    monkeypatch.setattr(tray_mod.threading, "Event", lambda: FakeEvent())
    monkeypatch.setattr("opentally_connector.setup_gui.run_setup_wizard",
                        lambda cfg, **k: calls.append("wizard") or True)

    cfg = ConnectorConfig()
    cfg.data_dir = str(tmp_path)
    tray_mod.run_tray(cfg)

    assert calls.index("icon") < calls.index("wizard") < calls.index("scheduler")


def test_wizard_can_preselect_lan(monkeypatch, tmp_path):
    """`setup --prefer-lan` (tray → 'Set up LAN mode…') must start on the LAN radio."""
    import sys
    import types

    from opentally_connector import setup_gui

    packed = []

    class W:
        def __init__(self, *a, **k):
            self._kids = []

        def pack(self, **k):
            packed.append(k.get("side", "top"))

        def grid(self, **k):
            pass

        def configure(self, **k):
            pass

        config = configure

        def bind(self, *a, **k):
            pass

        bind_all = bind

        def winfo_children(self):
            return self._kids

        def yview(self, *a, **k):
            pass

        yview_scroll = yview
        xview = yview

        def itemconfigure(self, *a, **k):
            pass

        def create_window(self, *a, **k):
            return 1

        def bbox(self, *a):
            return (0, 0, 10, 10)

        def mainloop(self):
            pass

        def destroy(self):
            pass

        def title(self, *a):
            pass

        def iconname(self, *a):
            pass

        def geometry(self, *a):
            pass

        def minsize(self, *a):
            pass

        def resizable(self, *a):
            pass

        def winfo_screenheight(self):
            return 1080

        def winfo_fpixels(self, *a):
            return 96.0

        def protocol(self, *a, **k):
            pass

        def deiconify(self):
            pass

        def lift(self):
            pass

        def attributes(self, *a):
            pass

        def focus_force(self):
            pass

        def after(self, *a, **k):
            pass

        def update_idletasks(self):
            pass

        def start(self, *a):
            pass

        def stop(self, *a):
            pass

        def get(self):
            return ""

        def set(self, v):
            pass

    class Var:
        def __init__(self, value=None):
            self._v = value

        def get(self):
            return self._v

        def set(self, v):
            self._v = v

    tk = types.SimpleNamespace(Tk=W, Canvas=W, StringVar=Var, BooleanVar=Var, TclError=Exception)
    ttk = types.SimpleNamespace(**{n: W for n in (
        "Frame", "Label", "LabelFrame", "Combobox", "Button", "Radiobutton",
        "Checkbutton", "Progressbar", "Scrollbar", "Entry")})
    mb = types.SimpleNamespace(showinfo=lambda *a, **k: None,
                               showwarning=lambda *a, **k: None,
                               showerror=lambda *a, **k: None)
    monkeypatch.setattr(setup_gui, "tk", tk, raising=False)
    monkeypatch.setattr(setup_gui, "ttk", ttk, raising=False)
    monkeypatch.setattr(setup_gui, "messagebox", mb, raising=False)

    cfg = ConnectorConfig()
    cfg.data_dir = str(tmp_path)
    wizard = setup_gui.SetupWizard(cfg, prefer_lan=True)
    assert wizard.mode.get() == "lan"

    other = setup_gui.SetupWizard(cfg)
    assert other.mode.get() == "server"
