"""The lazy Tk loader must bind ttk and messagebox to the right modules.

This exists because a swapped tuple assignment (`tk, ttk, messagebox = _tk,
_mb, _ttk`) shipped once: every widget call raised
`AttributeError: module 'tkinter.messagebox' has no attribute 'Frame'`
and the setup wizard died the moment it opened.
"""
import sys
import types


def _fake_tkinter():
    tk = types.ModuleType("tkinter")
    tk.TclError = Exception
    ttk = types.ModuleType("tkinter.ttk")
    ttk.Frame = type("Frame", (), {})
    ttk.Button = type("Button", (), {})
    mb = types.ModuleType("tkinter.messagebox")
    mb.showerror = lambda *a, **k: None
    mb.showinfo = lambda *a, **k: None
    tk.ttk = ttk
    tk.messagebox = mb
    return tk, ttk, mb


def test_load_tk_binds_modules_correctly(monkeypatch):
    from opentally_connector import setup_gui

    tk, ttk, mb = _fake_tkinter()
    monkeypatch.setitem(sys.modules, "tkinter", tk)
    monkeypatch.setitem(sys.modules, "tkinter.ttk", ttk)
    monkeypatch.setitem(sys.modules, "tkinter.messagebox", mb)
    for name in ("tk", "ttk", "messagebox"):
        monkeypatch.setattr(setup_gui, name, None)

    setup_gui._load_tk()

    assert setup_gui.tk is tk
    assert setup_gui.ttk is ttk, "ttk must be tkinter.ttk, not messagebox"
    assert setup_gui.messagebox is mb, "messagebox must be tkinter.messagebox"
    assert hasattr(setup_gui.ttk, "Frame")
    assert hasattr(setup_gui.messagebox, "showerror")


def test_load_tk_is_idempotent(monkeypatch):
    from opentally_connector import setup_gui

    tk, ttk, mb = _fake_tkinter()
    monkeypatch.setitem(sys.modules, "tkinter", tk)
    monkeypatch.setitem(sys.modules, "tkinter.ttk", ttk)
    monkeypatch.setitem(sys.modules, "tkinter.messagebox", mb)
    for name in ("tk", "ttk", "messagebox"):
        monkeypatch.setattr(setup_gui, name, None)

    setup_gui._load_tk()
    setup_gui._load_tk()
    assert setup_gui.ttk is ttk


def _build_wizard(monkeypatch, tmp_path):
    """Construct the wizard against a stub Tk and return (wizard, module)."""
    import types

    from opentally_connector import setup_gui
    from opentally_connector.config import ConnectorConfig

    class W:
        def __init__(self, *a, **k):
            self._kids = []
            self._opts = dict(k)
            self._packed = False

        def pack(self, **k):
            self._packed = True
        def grid(self, **k): pass
        def configure(self, **k):
            self._opts.update(k)
        config = configure
        def bind(self, *a, **k): pass
        bind_all = bind
        def winfo_children(self): return self._kids
        def yview(self, *a, **k): pass
        yview_scroll = yview
        xview = yview
        def itemconfigure(self, *a, **k): pass
        def create_window(self, *a, **k): return 1
        def bbox(self, *a): return (0, 0, 10, 10)
        def mainloop(self): pass
        def destroy(self): pass
        def protocol(self, *a, **k): pass
        def title(self, *a): pass
        def iconname(self, *a): pass
        def geometry(self, *a): pass
        def minsize(self, *a): pass
        def resizable(self, *a): pass
        def winfo_screenheight(self): return 1080
        def winfo_fpixels(self, *a): return 96.0
        def deiconify(self): pass
        def lift(self): pass
        def attributes(self, *a): pass
        def focus_force(self): pass
        def after(self, *a, **k): pass
        def update_idletasks(self): pass
        def start(self, *a): pass
        def stop(self, *a): pass
        def get(self): return ""
        def set(self, v): pass

    class Var:
        def __init__(self, value=None): self._v = value
        def get(self): return self._v
        def set(self, v): self._v = v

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
    return setup_gui.SetupWizard(cfg), setup_gui


def test_cancel_closes_cleanly(monkeypatch, tmp_path):
    """Cancelling must drop the Tk variables before destroying the root, or
    their __del__ later prints 'main thread is not in main loop'."""
    wizard, _ = _build_wizard(monkeypatch, tmp_path)
    wizard._cancel()
    assert wizard.ok is False
    assert wizard.root is None
    assert wizard.mode is None and wizard.status is None


def test_finished_closes_cleanly(monkeypatch, tmp_path):
    wizard, _ = _build_wizard(monkeypatch, tmp_path)
    wizard._finished(42)
    assert wizard.ok is True
    assert wizard.root is None
    assert wizard.pin is None


def test_lan_pin_field_is_on_screen(monkeypatch, tmp_path):
    """The PIN box existed but its frame was never packed, so it could not be
    seen or typed into. Assert every section that holds an input is placed."""
    wizard, _ = _build_wizard(monkeypatch, tmp_path)

    assert wizard.server_frame._packed, "server fields must be visible"
    assert wizard.lan_frame._packed, "LAN PIN row must be visible"
    assert wizard.pin_entry._packed, "the PIN entry itself must be placed"

    # a sensible PIN is offered so the user does not have to invent one
    assert len(wizard.pin.get()) >= 4

    # the field must be usable once LAN is chosen
    wizard.mode.set("lan")
    wizard._toggle_mode()
    assert wizard.pin_entry._opts.get("state", "normal") == "normal"
