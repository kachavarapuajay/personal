from __future__ import annotations

from datetime import date, datetime
from typing import Any, Iterable

# ---------------------------------------------------------------- money / dates

def num(value: Any, default: float = 0.0) -> float:
    """Tolerant numeric coercion: Tally sends numbers as strings, sometimes blank."""
    if value is None or value == "":
        return default
    if isinstance(value, (int, float)):
        return float(value)
    try:
        return float(str(value).replace(",", "").strip())
    except (TypeError, ValueError):
        return default


def money(value: Any) -> float:
    return round(num(value), 2)


_MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}


def parse_tally_date(value: Any) -> date | None:
    """Parse the date shapes Tally returns: 20250401, 1-Apr-2025, 01/04/2025."""
    if value is None or value == "":
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if isinstance(value, datetime):
        return value.date()
    text = str(value).strip()
    if len(text) == 8 and text.isdigit():
        try:
            return date(int(text[:4]), int(text[4:6]), int(text[6:]))
        except ValueError:
            return None
    for fmt in ("%d-%b-%Y", "%d-%b-%y", "%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%m/%d/%Y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    # 1-Apr-25 style with mixed case month
    parts = text.replace("/", "-").split("-")
    if len(parts) == 3:
        try:
            day, mon, year = parts
            month = _MONTHS.get(mon[:3].lower())
            if month:
                y = int(year)
                if y < 100:
                    y += 2000
                return date(y, month, int(day))
        except (ValueError, TypeError):
            return None
    return None


def fy_start_for(day: date) -> date:
    """Indian financial year starts on 1 April."""
    return date(day.year if day.month >= 4 else day.year - 1, 4, 1)


def fy_end_for(day: date) -> date:
    start = fy_start_for(day)
    return date(start.year + 1, 3, 31)


# ------------------------------------------------------- voucher type helpers

_SALES_HINTS = ("sales", "credit note", "delivery note")
_PURCHASE_HINTS = ("purchase", "debit note", "receipt note")


def _t(vtype: str | None) -> str:
    return (vtype or "").strip().lower()


def is_order(vtype: str | None) -> bool:
    return "order" in _t(vtype)


def is_sales(vtype: str | None) -> bool:
    t = _t(vtype)
    return any(h in t for h in _SALES_HINTS) and not is_order(vtype) and "return" not in t


def is_purchase(vtype: str | None) -> bool:
    t = _t(vtype)
    return any(h in t for h in _PURCHASE_HINTS) and not is_order(vtype)


def is_credit_note(vtype: str | None) -> bool:
    return "credit note" in _t(vtype)


def is_debit_note(vtype: str | None) -> bool:
    return "debit note" in _t(vtype)


def is_receipt(vtype: str | None) -> bool:
    t = _t(vtype)
    return "receipt" in t and "note" not in t and not is_order(vtype)


def is_payment(vtype: str | None) -> bool:
    t = _t(vtype)
    return "payment" in t and "note" not in t


def signed_amount(vtype: str | None, amount: float) -> float:
    """Sales/purchase are stored positive; notes subtract."""
    amt = abs(amount)
    if is_credit_note(vtype) or is_debit_note(vtype):
        return -amt
    return amt


# --------------------------------------------------------------- ageing

AGE_BUCKETS = (("0-30", 0, 30), ("31-60", 31, 60), ("61-90", 61, 90), ("90+", 91, 10_000))


def age_bucket(days: int) -> str:
    for label, low, high in AGE_BUCKETS:
        if low <= days <= high:
            return label
    return "90+"


def days_between(later: date, earlier: date) -> int:
    return max((later - earlier).days, 0)


def group_ancestors(parent: str | None, groups: dict[str, str | None]) -> Iterable[str]:
    """Yield the ledger's parent group and all its ancestors."""
    seen: set[str] = set()
    current = parent
    while current and current not in seen:
        seen.add(current)
        yield current
        current = groups.get(current)
