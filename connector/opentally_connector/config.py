from __future__ import annotations

import json
import os
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path


DEFAULT_LAN_PIN = "1234"


def default_data_dir() -> Path:
    override = os.environ.get("OPENTALLY_DATA_DIR")
    if override:
        return Path(override)
    if sys.platform.startswith("win"):
        base = os.environ.get("APPDATA") or str(Path.home())
        return Path(base) / "OpenTally"
    return Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config"))) / "opentally"


@dataclass
class ConnectorConfig:
    # Where Tally Prime is listening (F1 > Settings > Advanced Configuration > HTTP Server)
    tally_url: str = "http://127.0.0.1:9000"
    tally_company: str = ""          # blank = use the company open in Tally
    tally_timeout: int = 100

    # Cloud / server mode
    backend_url: str = ""            # e.g. https://tally.mycompany.in
    company_token: str = ""
    company_id: str = ""
    setup_key: str = ""
    verify_tls: bool = True

    # LAN mode: phone talks straight to this PC
    lan_enabled: bool = True
    lan_port: int = 9100
    lan_pin: str = DEFAULT_LAN_PIN
    lan_host: str = "0.0.0.0"

    # Behaviour
    sync_interval_seconds: int = 300
    full_sync_on_start: bool = False
    sync_window_days: int = 400      # how much voucher history to pull
    batch_size: int = 500
    import_outbox: bool = True
    log_level: str = "INFO"
    data_dir: str = field(default_factory=lambda: str(default_data_dir()))

    def is_configured(self) -> bool:
        """True once this PC has been authorised, by server login or a LAN PIN."""
        if self.backend_url and self.company_token:
            return True
        return bool(self.lan_pin) and self.lan_pin != DEFAULT_LAN_PIN

    @property
    def config_path(self) -> Path:
        return Path(self.data_dir) / "connector.json"

    @property
    def db_path(self) -> Path:
        return Path(self.data_dir) / "local.db"

    @property
    def local_db_url(self) -> str:
        return f"sqlite:///{self.db_path}"

    def save(self) -> Path:
        Path(self.data_dir).mkdir(parents=True, exist_ok=True)
        path = self.config_path
        path.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")
        try:  # keep the PIN and token private on POSIX; Windows ACLs inherit from APPDATA
            if os.name == "posix":
                path.chmod(0o600)
        except OSError:
            pass
        return path

    @classmethod
    def load(cls, path: str | os.PathLike | None = None) -> "ConnectorConfig":
        cfg = cls()
        target = Path(path) if path else cfg.config_path
        if target.exists():
            data = json.loads(target.read_text(encoding="utf-8"))
            for key, value in data.items():
                if hasattr(cfg, key):
                    setattr(cfg, key, value)
        return cfg
