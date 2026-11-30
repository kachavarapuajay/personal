"""OpenTally core: shared models, sync engine and analytics.

Used by both the self-hosted backend (server mode) and the Windows connector
(LAN mode) so the phone app sees identical reports either way.
"""

from .db import init_db, make_engine, make_session_factory
from .models import (
    AppUser,
    BillAllocation,
    Company,
    Device,
    FollowUp,
    Ledger,
    LedgerGroup,
    OutboxEntry,
    Reminder,
    StockGroup,
    StockItem,
    SyncCursor,
    Visit,
    Voucher,
    VoucherItemLine,
    VoucherLine,
)

__all__ = [
    "init_db", "make_engine", "make_session_factory",
    "AppUser", "BillAllocation", "Company", "Device", "FollowUp", "Ledger",
    "LedgerGroup", "OutboxEntry", "Reminder", "StockGroup", "StockItem",
    "SyncCursor", "Visit", "Voucher", "VoucherItemLine", "VoucherLine",
]
__version__ = "0.1.0"
