"""Installer for the portable Windows build.

Ships as `Setup.exe` (a copy of python.exe whose sitecustomize runs this file).
It copies the bundle next to itself into %LOCALAPPDATA%\\Programs, creates
shortcuts, registers an uninstaller, and starts the setup wizard.

    Setup.exe                 install
    Setup.exe --uninstall     remove
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

APP_NAME = "OpenTally Connector"
APP_VERSION = "0.1.0"
APP_EXE = "OpenTallyConnector.exe"
UNINSTALL_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\OpenTallyConnector"
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


# ----------------------------------------------------------------- helpers

def _tk():
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    return tk, ttk, messagebox, filedialog


def default_target() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home())
    return Path(base) / "Programs" / APP_NAME


def source_dir() -> Path:
    return Path(sys.executable).resolve().parent


def _shortcut(link: Path, target_exe: Path, workdir: Path, description: str) -> None:
    """Create a .lnk through WScript.Shell — no extra Python packages needed."""
    script = (
        "$s = (New-Object -COM WScript.Shell).CreateShortcut('{link}');"
        "$s.TargetPath = '{target}';"
        "$s.WorkingDirectory = '{work}';"
        "$s.IconLocation = '{target}';"
        "$s.Description = '{desc}';"
        "$s.Save()"
    ).format(link=str(link), target=str(target_exe), work=str(workdir), desc=description)
    subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
        capture_output=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def _write_registry(target: Path) -> None:
    import winreg

    exe = target / APP_EXE
    pythonw = target / "pythonw.exe"
    uninstaller = target / "Lib" / "site-packages" / "opentally_installer.py"
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY) as key:
        winreg.SetValueEx(key, "DisplayName", 0, winreg.REG_SZ, APP_NAME)
        winreg.SetValueEx(key, "DisplayVersion", 0, winreg.REG_SZ, APP_VERSION)
        winreg.SetValueEx(key, "Publisher", 0, winreg.REG_SZ, "OpenTally contributors")
        winreg.SetValueEx(key, "DisplayIcon", 0, winreg.REG_SZ, str(exe))
        winreg.SetValueEx(key, "InstallLocation", 0, winreg.REG_SZ, str(target))
        winreg.SetValueEx(key, "NoModify", 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(key, "NoRepair", 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(
            key, "UninstallString", 0, winreg.REG_SZ,
            f'"{pythonw}" "{uninstaller}" --uninstall',
        )


def _set_autostart(enabled: bool, target: Path) -> None:
    import winreg

    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
        if enabled:
            winreg.SetValueEx(key, "OpenTallyConnector", 0, winreg.REG_SZ,
                              f'"{target / APP_EXE}" tray')
        else:
            try:
                winreg.DeleteValue(key, "OpenTallyConnector")
            except FileNotFoundError:
                pass


def _ignore(directory: str, names: list[str]) -> set[str]:
    skip = {"Setup.exe", "Setup-script.py", "__pycache__", ".git"}
    return {n for n in names if n in skip or n.endswith(".pyc")}


# ----------------------------------------------------------------- install

def install(target: Path, desktop: bool, autostart: bool, launch: bool, progress) -> None:
    src = source_dir()
    if target.exists():
        shutil.rmtree(target, ignore_errors=True)
    target.mkdir(parents=True, exist_ok=True)

    entries = [p for p in src.iterdir() if p.name not in {"Setup.exe", "__pycache__"}]
    for index, entry in enumerate(entries, start=1):
        progress(f"Copying {entry.name}… ({index}/{len(entries)})")
        if entry.is_dir():
            shutil.copytree(entry, target / entry.name, ignore=_ignore, dirs_exist_ok=True)
        else:
            shutil.copy2(entry, target / entry.name)

    progress("Creating shortcuts…")
    exe = target / APP_EXE
    start_menu = Path(os.environ["APPDATA"]) / "Microsoft" / "Windows" / "Start Menu" / "Programs"
    start_menu.mkdir(parents=True, exist_ok=True)
    _shortcut(start_menu / f"{APP_NAME}.lnk", exe, target, "OpenTally Connector")
    _shortcut(start_menu / f"{APP_NAME} — Setup.lnk", exe, target, "Connect Tally Prime")
    if desktop:
        desktop_dir = Path(os.environ.get("USERPROFILE", str(Path.home()))) / "Desktop"
        if desktop_dir.exists():
            _shortcut(desktop_dir / f"{APP_NAME}.lnk", exe, target, "OpenTally Connector")

    progress("Registering the uninstaller…")
    _write_registry(target)
    _set_autostart(autostart, target)

    if launch:
        progress("Starting OpenTally Connector…")
        subprocess.Popen([str(exe)], cwd=str(target), close_fds=True)


def uninstall() -> None:
    import winreg

    target = Path(sys.executable).resolve().parent
    start_menu = Path(os.environ["APPDATA"]) / "Microsoft" / "Windows" / "Start Menu" / "Programs"
    for name in (f"{APP_NAME}.lnk", f"{APP_NAME} — Setup.lnk"):
        try:
            (start_menu / name).unlink()
        except FileNotFoundError:
            pass
    for desktop_dir in {Path(os.environ.get("USERPROFILE", "")) / "Desktop",
                        Path(os.environ.get("USERPROFILE", "")) / "OneDrive" / "Desktop"}:
        try:
            (desktop_dir / f"{APP_NAME}.lnk").unlink()
        except (FileNotFoundError, OSError):
            pass

    for key_path, value in ((UNINSTALL_KEY, None), (RUN_KEY, "OpenTallyConnector")):
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_SET_VALUE) as key:
                if value:
                    winreg.DeleteValue(key, value)
                else:
                    winreg.CloseKey(key)
            if value is None:
                winreg.DeleteKey(winreg.HKEY_CURRENT_USER, key_path)
        except (FileNotFoundError, OSError):
            pass

    # the running interpreter lives inside the folder we are deleting
    subprocess.Popen(
        f'cmd /c ping -n 3 127.0.0.1 >nul & rmdir /s /q "{target}"',
        shell=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


# ----------------------------------------------------------------- ui

def gui() -> int:
    tk, ttk, messagebox, filedialog = _tk()
    root = tk.Tk()
    root.title(f"{APP_NAME} {APP_VERSION} — Setup")
    root.geometry("580x400")
    root.resizable(False, False)

    frame = ttk.Frame(root, padding=20)
    frame.pack(fill="both", expand=True)

    ttk.Label(frame, text=f"Install {APP_NAME}", font=("Segoe UI", 15, "bold")).pack(anchor="w")
    ttk.Label(frame, foreground="#475569", wraplength=520, justify="left",
              text="Connects Tally Prime on this PC to your OpenTally server (or serves the "
                   "phone directly over Wi-Fi). The setup wizard opens after installing."
              ).pack(anchor="w", pady=(2, 16))

    target = tk.StringVar(value=str(default_target()))
    line = ttk.Frame(frame)
    line.pack(fill="x")
    ttk.Label(line, text="Install to").pack(side="left")
    ttk.Entry(line, textvariable=target).pack(side="left", fill="x", expand=True, padx=8)

    def browse() -> None:
        chosen = filedialog.askdirectory(initialdir=str(Path(target.get()).parent))
        if chosen:
            target.set(str(Path(chosen) / APP_NAME))

    ttk.Button(line, text="Browse…", command=browse).pack(side="right")

    desktop = tk.BooleanVar(value=True)
    autostart = tk.BooleanVar(value=True)
    launch = tk.BooleanVar(value=True)
    ttk.Checkbutton(frame, text="Create a desktop shortcut", variable=desktop).pack(anchor="w", pady=(12, 0))
    ttk.Checkbutton(frame, text="Start automatically when I sign in", variable=autostart).pack(anchor="w")
    ttk.Checkbutton(frame, text="Open the setup wizard when finished", variable=launch).pack(anchor="w")

    status = tk.StringVar(value="Ready to install.")
    ttk.Label(frame, textvariable=status, foreground="#0f766e", wraplength=520,
              justify="left").pack(anchor="w", pady=(16, 4))
    bar = ttk.Progressbar(frame, mode="indeterminate")
    bar.pack(fill="x")

    buttons = ttk.Frame(frame)
    buttons.pack(fill="x", side="bottom", pady=(18, 0))
    install_button = ttk.Button(buttons, text="Install")
    install_button.pack(side="right")
    ttk.Button(buttons, text="Cancel", command=root.destroy).pack(side="right", padx=8)

    def progress(message: str) -> None:
        status.set(message)
        root.update_idletasks()

    def do_install() -> None:
        install_button.configure(state="disabled")
        bar.start(12)
        try:
            install(Path(target.get()), desktop.get(), autostart.get(), launch.get(), progress)
            bar.stop()
            status.set("Installed.")
            messagebox.showinfo(APP_NAME, f"Installed to:\n{target.get()}")
            root.destroy()
        except Exception as exc:  # permission, disk, antivirus
            bar.stop()
            install_button.configure(state="normal")
            status.set(f"Failed: {exc}")
            messagebox.showerror(APP_NAME, str(exc))

    install_button.configure(command=do_install)
    root.mainloop()
    return 0


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if "--uninstall" in args:
        tk, ttk, messagebox, _ = _tk()
        root = tk.Tk()
        root.withdraw()
        if messagebox.askyesno(APP_NAME, "Remove OpenTally Connector from this PC?"):
            uninstall()
            messagebox.showinfo(APP_NAME, "Removed. Your settings in %APPDATA%\\OpenTally were kept.")
        root.destroy()
        return 0
    return gui()


if __name__ == "__main__":
    raise SystemExit(main())
