from __future__ import annotations

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from .models import Base


def make_engine(url: str, echo: bool = False) -> Engine:
    kwargs: dict = {"future": True, "echo": echo, "pool_pre_ping": True}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    engine = create_engine(url, **kwargs)
    if url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def _sqlite_pragmas(dbapi_conn, _record):  # pragma: no cover - driver hook
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.execute("PRAGMA journal_mode=WAL")
            cur.close()
    return engine


def make_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, expire_on_commit=False, future=True)


def init_db(engine: Engine) -> None:
    Base.metadata.create_all(engine)
    _add_missing_columns(engine)


def _add_missing_columns(engine: Engine) -> None:
    """Forward-migration for databases created before a column existed."""
    from sqlalchemy import inspect, text

    inspector = inspect(engine)
    if "outbox" not in inspector.get_table_names():
        return
    columns = {c["name"] for c in inspector.get_columns("outbox")}
    with engine.begin() as conn:
        if "client_id" not in columns:
            conn.execute(text("ALTER TABLE outbox ADD COLUMN client_id VARCHAR(64)"))
        conn.execute(text(
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_outbox_client_id "
            "ON outbox (company_id, client_id)"
        ))
