"""Reporting engine. Pure SQLAlchemy + Python so it runs on SQLite or Postgres,
and identically inside the backend (server mode) and the connector (LAN mode).
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta

from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session

from .models import (
    BillAllocation,
    FollowUp,
    Ledger,
    LedgerGroup,
    StockItem,
    Visit,
    Voucher,
    VoucherItemLine,
    VoucherLine,
)
from .utils import (
    AGE_BUCKETS,
    age_bucket,
    days_between,
    group_ancestors,
    is_credit_note,
    is_debit_note,
    is_order,
    is_payment,
    is_purchase,
    is_receipt,
    is_sales,
    money,
)

DEBTOR_ROOTS = ("Sundry Debtors", "Debtors")
CREDITOR_ROOTS = ("Sundry Creditors", "Creditors")
CASH_ROOTS = ("Cash-in-Hand", "Cash & Cash Equivalents", "Bank Accounts", "Bank OD A/c")
TAX_KEYWORDS = {"cgst": "cgst", "sgst": "sgst", "igst": "igst", "cess": "cess"}


class NotFound(LookupError):
    pass


# ------------------------------------------------------------------ helpers

def _group_map(session: Session, company_id: str) -> dict[str, str | None]:
    return {
        g.name: g.parent
        for g in session.execute(select(LedgerGroup).where(LedgerGroup.company_id == company_id)).scalars()
    }


def _under(parent: str | None, roots: tuple[str, ...], groups: dict[str, str | None]) -> bool:
    if not parent:
        return False
    for name in group_ancestors(parent, groups):
        if name in roots:
            return True
    if not groups:  # connector did not send the group tree yet: fall back to names
        p = parent.lower()
        return any(r.lower() in p for r in roots)
    return False


def _ledgers_under(session: Session, company_id: str, roots: tuple[str, ...]) -> list[Ledger]:
    groups = _group_map(session, company_id)
    ledgers = session.execute(select(Ledger).where(Ledger.company_id == company_id)).scalars().all()
    return [l for l in ledgers if _under(l.parent, roots, groups)]


def _vouchers(session: Session, company_id: str, dfrom: date, dto: date, types: list[str] | None = None):
    q = select(Voucher).where(
        Voucher.company_id == company_id,
        Voucher.date >= dfrom,
        Voucher.date <= dto,
        Voucher.is_cancelled.is_(False),
    )
    if types:
        q = q.where(Voucher.voucher_type.in_(types))
    return session.execute(q.order_by(Voucher.date, Voucher.id)).scalars().all()


def _ledger_movement(session: Session, company_id: str, ledger_name: str, dfrom: date, dto: date):
    """Return (debit, credit) for a ledger between two dates."""
    debit = func.coalesce(
        func.sum(case((VoucherLine.is_debit.is_(True), VoucherLine.amount), else_=0)), 0
    )
    credit = func.coalesce(
        func.sum(case((VoucherLine.is_debit.is_(True), 0), else_=VoucherLine.amount)), 0
    )
    row = session.execute(
        select(debit, credit)
        .join(Voucher, Voucher.id == VoucherLine.voucher_id)
        .where(
            Voucher.company_id == company_id,
            VoucherLine.ledger_name == ledger_name,
            Voucher.date >= dfrom,
            Voucher.date <= dto,
            Voucher.is_cancelled.is_(False),
        )
    ).one()
    return money(row[0]), money(row[1])


# ------------------------------------------------------------------ outstanding

def _bill_positions(session: Session, company_id: str, ledger_names: list[str]):
    """Open bill references per (ledger, bill)."""
    if not ledger_names:
        return {}, {}
    rows = session.execute(
        select(
            BillAllocation.ledger_name,
            BillAllocation.bill_name,
            BillAllocation.bill_type,
            BillAllocation.amount,
            Voucher.date,
        )
        .join(Voucher, Voucher.id == BillAllocation.voucher_id)
        .where(
            BillAllocation.company_id == company_id,
            BillAllocation.ledger_name.in_(ledger_names),
            Voucher.is_cancelled.is_(False),
        )
    ).all()

    bills: dict[tuple[str, str], dict] = {}
    settled: dict[tuple[str, str], float] = defaultdict(float)
    for ledger_name, bill_name, bill_type, amount, vdate in rows:
        key = (ledger_name, bill_name or "")
        bt = (bill_type or "").lower()
        if "new" in bt:
            entry = bills.setdefault(key, {"amount": 0.0, "date": vdate})
            entry["amount"] += abs(float(amount or 0))
            if vdate and (entry["date"] is None or vdate < entry["date"]):
                entry["date"] = vdate
        elif "agst" in bt or "against" in bt or "advance" in bt:
            settled[key] += abs(float(amount or 0))
        elif "on account" in bt:
            settled[(ledger_name, "__onaccount__")] += abs(float(amount or 0))
    return bills, settled


def outstanding(
    session: Session,
    company_id: str,
    as_on: date | None = None,
    side: str = "receivable",
    limit: int | None = None,
    search: str | None = None,
) -> dict:
    """Receivables or payables with ageing, built from bill-wise references."""
    as_on = as_on or date.today()
    roots = DEBTOR_ROOTS if side == "receivable" else CREDITOR_ROOTS
    ledgers = _ledgers_under(session, company_id, roots)
    if search:
        s = search.lower()
        ledgers = [l for l in ledgers if s in l.name.lower()]
    sign = 1 if side == "receivable" else -1
    names = [l.name for l in ledgers]
    bills, settled = _bill_positions(session, company_id, names)

    by_ledger: dict[str, list[dict]] = defaultdict(list)
    for (ledger_name, bill_name), entry in bills.items():
        open_amt = entry["amount"] - settled.get((ledger_name, bill_name), 0.0)
        if open_amt <= 0.05:
            continue
        bdate = entry["date"] or as_on
        by_ledger[ledger_name].append(
            {
                "bill": bill_name,
                "date": bdate.isoformat(),
                "amount": money(open_amt),
                "days": days_between(as_on, bdate),
            }
        )

    parties = []
    totals = {label: 0.0 for label, _, _ in AGE_BUCKETS}
    total_amount = total_overdue = 0.0
    for ledger in ledgers:
        amount = money(sign * float(ledger.closing_balance or 0))
        if abs(amount) < 0.05:
            continue
        buckets = {label: 0.0 for label, _, _ in AGE_BUCKETS}
        open_bills = sorted(by_ledger.get(ledger.name, []), key=lambda b: b["date"])
        billed = sum(b["amount"] for b in open_bills)
        target = abs(amount)

        # Tally's bill references and the ledger balance normally agree. When they
        # do not (unallocated receipts, on-account entries), the ledger balance wins
        # for the amount and the bills only decide the age split.
        scale = (target / billed) if billed > 0 and target + 0.05 < billed else 1.0
        for bill in open_bills:
            buckets[age_bucket(bill["days"])] += bill["amount"] * scale
        allocated = sum(buckets.values())
        if target - allocated > 0.05:  # unbilled / on-account balance
            buckets["0-30"] += target - allocated
        for label in buckets:
            buckets[label] = money(buckets[label])
            totals[label] += buckets[label]
        overdue = money(sum(v for k, v in buckets.items() if k != "0-30"))
        total_amount += amount
        total_overdue += overdue
        parties.append(
            {
                "party": ledger.name,
                "amount": amount,
                "overdue": overdue,
                "oldest_days": max([b["days"] for b in open_bills], default=0),
                "buckets": buckets,
                "bills": open_bills,
                "bills_total": money(billed),
                "reconciled": abs(billed - target) <= 0.05,
                "phone": ledger.phone,
                "email": ledger.email,
                "gstin": ledger.gstin,
            }
        )
    parties.sort(key=lambda p: p["amount"], reverse=True)
    if limit:
        parties = parties[:limit]
    return {
        "side": side,
        "as_on": as_on.isoformat(),
        "total": money(total_amount),
        "overdue": money(total_overdue),
        "buckets": {k: money(v) for k, v in totals.items()},
        "parties": parties,
    }


# ------------------------------------------------------------------ dashboard

def _month_key(d: date) -> str:
    return f"{d.year:04d}-{d.month:02d}"


def dashboard(session: Session, company_id: str, dfrom: date, dto: date) -> dict:
    vouchers = _vouchers(session, company_id, dfrom, dto)

    totals = defaultdict(float)
    counts = defaultdict(int)
    trend: dict[str, dict[str, float]] = defaultdict(lambda: {"sales": 0.0, "purchase": 0.0})
    by_customer: dict[str, float] = defaultdict(float)
    for v in vouchers:
        amount = abs(float(v.amount or 0))
        if is_sales(v.voucher_type):
            signed = -amount if is_credit_note(v.voucher_type) else amount
            totals["sales"] += signed
            trend[_month_key(v.date)]["sales"] += signed
            if v.party_ledger:
                by_customer[v.party_ledger] += signed
            counts["sales_invoices"] += 1
        elif is_purchase(v.voucher_type):
            signed = -amount if is_debit_note(v.voucher_type) else amount
            totals["purchase"] += signed
            trend[_month_key(v.date)]["purchase"] += signed
            counts["purchase_invoices"] += 1
        elif is_receipt(v.voucher_type):
            totals["receipts"] += amount
        elif is_payment(v.voucher_type):
            totals["payments"] += amount
        elif is_order(v.voucher_type):
            totals["orders"] += amount
            counts["orders"] += 1
        else:
            totals["other"] += amount

    recv = outstanding(session, company_id, dto, "receivable")
    pay = outstanding(session, company_id, dto, "payable")

    cash_bank = sum(
        float(l.closing_balance or 0) for l in _ledgers_under(session, company_id, CASH_ROOTS)
    )

    top_items = session.execute(
        select(
            VoucherItemLine.stock_item,
            func.sum(VoucherItemLine.amount),
            func.sum(VoucherItemLine.qty),
        )
        .join(Voucher, Voucher.id == VoucherItemLine.voucher_id)
        .where(
            Voucher.company_id == company_id,
            Voucher.date >= dfrom,
            Voucher.date <= dto,
            Voucher.is_cancelled.is_(False),
        )
        .group_by(VoucherItemLine.stock_item)
        .order_by(func.sum(VoucherItemLine.amount).desc())
        .limit(5)
    ).all()

    top_customers = sorted(by_customer.items(), key=lambda kv: kv[1], reverse=True)[:5]

    return {
        "from": dfrom.isoformat(),
        "to": dto.isoformat(),
        "sales": money(totals["sales"]),
        "purchase": money(totals["purchase"]),
        "receipts": money(totals["receipts"]),
        "payments": money(totals["payments"]),
        "orders": money(totals["orders"]),
        "receivable": money(recv["total"]),
        "receivable_overdue": money(recv["overdue"]),
        "payable": money(pay["total"]),
        "payable_overdue": money(pay["overdue"]),
        "cash_bank": money(cash_bank),
        "counts": dict(counts),
        "trend": [
            {"month": k, "sales": money(v["sales"]), "purchase": money(v["purchase"])}
            for k, v in sorted(trend.items())
        ],
        "top_customers": [
            {"party": name, "amount": money(amount)} for name, amount in top_customers
        ],
        "top_items": [
            {"item": name, "amount": money(amt), "qty": float(qty or 0)}
            for name, amt, qty in top_items
        ],
    }


# ------------------------------------------------------------------ sales / purchase analysis

def analysis(
    session: Session,
    company_id: str,
    dfrom: date,
    dto: date,
    kind: str = "sales",
    group_by: str = "customer",
    limit: int | None = 50,
) -> dict:
    """kind: sales|purchase. group_by: customer|item|stock_group|ledger_group|month."""
    want_sales = kind == "sales"
    match = (lambda t: is_sales(t)) if want_sales else (lambda t: is_purchase(t))
    sign_for = (
        (lambda t: -1 if is_credit_note(t) else 1) if want_sales
        else (lambda t: -1 if is_debit_note(t) else 1)
    )
    vouchers = [v for v in _vouchers(session, company_id, dfrom, dto) if match(v.voucher_type)]
    if not vouchers:
        return {"kind": kind, "group_by": group_by, "rows": [], "total": 0.0, "from": dfrom.isoformat(), "to": dto.isoformat()}

    groups = _group_map(session, company_id)
    item_parent = {
        i.name: i.parent
        for i in session.execute(select(StockItem).where(StockItem.company_id == company_id)).scalars()
    }
    ledger_parent = {
        l.name: l.parent
        for l in session.execute(select(Ledger).where(Ledger.company_id == company_id)).scalars()
    }

    rows: dict[str, dict] = defaultdict(lambda: {"amount": 0.0, "qty": 0.0, "count": 0})
    if group_by in ("customer", "ledger_group", "month"):
        for v in vouchers:
            if group_by == "month":
                key = _month_key(v.date)
            elif group_by == "customer":
                key = v.party_ledger or "(no party)"
            else:
                key = ledger_parent.get(v.party_ledger or "", "(no group)") or "(no group)"
            rows[key]["amount"] += sign_for(v.voucher_type) * abs(float(v.amount or 0))
            rows[key]["count"] += 1
    else:
        voucher_ids = [v.id for v in vouchers]
        sign_by_id = {v.id: sign_for(v.voucher_type) for v in vouchers}
        date_by_id = {v.id: v.date for v in vouchers}
        lines = session.execute(
            select(VoucherItemLine.voucher_id, VoucherItemLine.stock_item, VoucherItemLine.amount, VoucherItemLine.qty)
            .where(VoucherItemLine.voucher_id.in_(voucher_ids))
        ).all()
        for vid, item_name, amount, qty in lines:
            if group_by == "item":
                key = item_name
            elif group_by == "stock_group":
                key = item_parent.get(item_name, "(no group)") or "(no group)"
            else:
                key = _month_key(date_by_id[vid])
            rows[key]["amount"] += sign_by_id[vid] * abs(float(amount or 0))
            rows[key]["qty"] += sign_by_id[vid] * abs(float(qty or 0))
            rows[key]["count"] += 1

    total = sum(r["amount"] for r in rows.values())
    out = [
        {
            "key": k,
            "amount": money(v["amount"]),
            "qty": round(v["qty"], 3),
            "count": v["count"],
            "share": round((v["amount"] / total * 100) if total else 0, 1),
        }
        for k, v in rows.items()
    ]
    out.sort(key=lambda r: r["amount"], reverse=True)
    if limit:
        out = out[:limit]
    return {
        "kind": kind,
        "group_by": group_by,
        "from": dfrom.isoformat(),
        "to": dto.isoformat(),
        "total": money(total),
        "rows": out,
    }


# ------------------------------------------------------------------ GST

def gst_summary(session: Session, company_id: str, dfrom: date, dto: date) -> dict:
    tax_rows = session.execute(
        select(
            Voucher.date,
            Voucher.voucher_type,
            Voucher.party_ledger,
            VoucherLine.ledger_name,
            VoucherLine.amount,
        )
        .join(Voucher, Voucher.id == VoucherLine.voucher_id)
        .where(
            Voucher.company_id == company_id,
            Voucher.date >= dfrom,
            Voucher.date <= dto,
            Voucher.is_cancelled.is_(False),
            or_(*[func.lower(VoucherLine.ledger_name).like(f"%{k}%") for k in TAX_KEYWORDS]),
        )
    ).all()

    months: dict[str, dict] = defaultdict(
        lambda: {
            "output_taxable": 0.0, "output_tax": defaultdict(float),
            "input_taxable": 0.0, "input_tax": defaultdict(float),
            "b2b_taxable": 0.0, "b2c_taxable": 0.0, "invoices": 0,
        }
    )
    for vdate, vtype, _party, ledger_name, amount in tax_rows:
        lower = (ledger_name or "").lower()
        kind = next((v for k, v in TAX_KEYWORDS.items() if k in lower), None)
        if not kind:
            continue
        bucket = months[_month_key(vdate)]
        if is_sales(vtype):
            bucket["output_tax"][kind] += abs(float(amount or 0))
        elif is_purchase(vtype):
            bucket["input_tax"][kind] += abs(float(amount or 0))

    gstin_by_party = {
        l.name: l.gstin
        for l in session.execute(select(Ledger).where(Ledger.company_id == company_id)).scalars()
    }
    for v in _vouchers(session, company_id, dfrom, dto):
        bucket = months[_month_key(v.date)]
        if is_sales(v.voucher_type):
            bucket["output_taxable"] += abs(float(v.amount or 0))
            bucket["invoices"] += 1
            if gstin_by_party.get(v.party_ledger or ""):
                bucket["b2b_taxable"] += abs(float(v.amount or 0))
            else:
                bucket["b2c_taxable"] += abs(float(v.amount or 0))
        elif is_purchase(v.voucher_type):
            bucket["input_taxable"] += abs(float(v.amount or 0))

    rows = []
    for month, b in sorted(months.items()):
        out_tax = sum(b["output_tax"].values())
        in_tax = sum(b["input_tax"].values())
        rows.append(
            {
                "month": month,
                "invoices": b["invoices"],
                "output_taxable": money(b["output_taxable"] - out_tax),
                "output_tax": {k: money(v) for k, v in b["output_tax"].items()},
                "output_tax_total": money(out_tax),
                "input_taxable": money(b["input_taxable"] - in_tax),
                "input_tax": {k: money(v) for k, v in b["input_tax"].items()},
                "input_tax_total": money(in_tax),
                "net_payable": money(out_tax - in_tax),
                "b2b_taxable": money(b["b2b_taxable"] - out_tax),
                "b2c_taxable": money(b["b2c_taxable"]),
            }
        )
    return {
        "from": dfrom.isoformat(),
        "to": dto.isoformat(),
        "months": rows,
        "note": "Summary computed from tax ledgers in Tally. Reconcile with your GSTR filing before use.",
    }


# ------------------------------------------------------------------ ledger / daybook

def ledger_report(
    session: Session, company_id: str, ledger_name: str, dfrom: date, dto: date
) -> dict:
    ledger = session.execute(
        select(Ledger).where(Ledger.company_id == company_id, Ledger.name == ledger_name)
    ).scalar_one_or_none()
    if ledger is None:
        raise NotFound(f"ledger not found: {ledger_name}")

    as_on = ledger.balance_as_on or dto
    if as_on < dto:
        as_on = dto
    after_debit, after_credit = _ledger_movement(
        session, company_id, ledger_name, dto + timedelta(days=1), as_on
    )
    in_debit, in_credit = _ledger_movement(session, company_id, ledger_name, dfrom, dto)

    closing_at_to = money(float(ledger.closing_balance or 0) - (after_debit - after_credit))
    opening = money(closing_at_to - (in_debit - in_credit))

    rows = session.execute(
        select(
            Voucher.date, Voucher.voucher_type, Voucher.number, Voucher.narration,
            VoucherLine.amount, VoucherLine.is_debit, Voucher.id,
        )
        .join(Voucher, Voucher.id == VoucherLine.voucher_id)
        .where(
            Voucher.company_id == company_id,
            VoucherLine.ledger_name == ledger_name,
            Voucher.date >= dfrom,
            Voucher.date <= dto,
            Voucher.is_cancelled.is_(False),
        )
        .order_by(Voucher.date, Voucher.id)
    ).all()

    balance = opening
    txns = []
    for vdate, vtype, number, narration, amount, is_debit, vid in rows:
        amt = float(amount or 0)
        debit = amt if is_debit else 0.0
        credit = 0.0 if is_debit else amt
        balance = money(balance + debit - credit)
        txns.append(
            {
                "voucher_id": vid,
                "date": vdate.isoformat(),
                "voucher_type": vtype,
                "number": number,
                "narration": narration,
                "debit": money(debit),
                "credit": money(credit),
                "balance": balance,
            }
        )
    return {
        "ledger": ledger.name,
        "parent": ledger.parent,
        "gstin": ledger.gstin,
        "phone": ledger.phone,
        "email": ledger.email,
        "from": dfrom.isoformat(),
        "to": dto.isoformat(),
        "opening": opening,
        "closing": money(balance),
        "debit_total": money(in_debit),
        "credit_total": money(in_credit),
        "transactions": txns,
    }


def daybook(
    session: Session, company_id: str, dfrom: date, dto: date, voucher_types: list[str] | None = None
) -> dict:
    vouchers = _vouchers(session, company_id, dfrom, dto, voucher_types)
    types = defaultdict(int)
    for v in vouchers:
        types[v.voucher_type] += 1
    return {
        "from": dfrom.isoformat(),
        "to": dto.isoformat(),
        "count": len(vouchers),
        "voucher_types": [{"type": k, "count": c} for k, c in sorted(types.items())],
        "vouchers": [_voucher_dict(v, with_detail=False) for v in vouchers],
    }


def _voucher_dict(v: Voucher, with_detail: bool = True) -> dict:
    data = {
        "id": v.id,
        "guid": v.guid,
        "date": v.date.isoformat(),
        "voucher_type": v.voucher_type,
        "number": v.number,
        "reference": v.reference,
        "party": v.party_ledger,
        "amount": money(abs(float(v.amount or 0))),
        "narration": v.narration,
        "place_of_supply": v.place_of_supply,
        "created_by_app": v.created_by_app,
    }
    if with_detail:
        data["lines"] = [
            {"ledger": l.ledger_name, "amount": money(l.amount), "is_debit": l.is_debit}
            for l in v.lines
        ]
        data["items"] = [
            {
                "item": i.stock_item, "qty": float(i.qty or 0), "rate": money(i.rate),
                "amount": money(i.amount), "uom": i.uom, "godown": i.godown,
                "hsn": i.hsn, "gst_rate": i.gst_rate,
            }
            for i in v.items
        ]
        data["bills"] = [
            {"bill": b.bill_name, "type": b.bill_type, "amount": money(b.amount)} for b in v.bills
        ]
    return data


def voucher_detail(session: Session, company_id: str, voucher_id: int) -> dict:
    v = session.execute(
        select(Voucher).where(Voucher.company_id == company_id, Voucher.id == voucher_id)
    ).scalar_one_or_none()
    if v is None:
        raise NotFound("voucher not found")
    return _voucher_dict(v)


# ------------------------------------------------------------------ stock

def stock_summary(
    session: Session, company_id: str, low_only: bool = False, limit: int | None = None
) -> dict:
    items = session.execute(
        select(StockItem).where(StockItem.company_id == company_id).order_by(StockItem.name)
    ).scalars().all()
    rows = []
    total_value = 0.0
    for i in items:
        value = float(i.closing_value or 0)
        total_value += value
        low = i.reorder_level is not None and float(i.closing_qty or 0) <= float(i.reorder_level or 0)
        if low_only and not low:
            continue
        rows.append(
            {
                "item": i.name,
                "group": i.parent,
                "uom": i.uom,
                "hsn": i.hsn,
                "gst_rate": i.gst_rate,
                "qty": round(float(i.closing_qty or 0), 3),
                "value": money(value),
                "reorder_level": i.reorder_level,
                "low_stock": low,
            }
        )
    rows.sort(key=lambda r: r["value"], reverse=True)
    if limit:
        rows = rows[:limit]
    return {
        "total_value": money(total_value),
        "count": len(rows),
        "low_stock_count": sum(1 for r in rows if r["low_stock"]),
        "items": rows,
    }


def stock_movement(session: Session, company_id: str, days: int = 30, limit: int = 25) -> dict:
    """Fast, slow and dead stock based on outward quantity in the window."""
    dto = date.today()
    dfrom = dto - timedelta(days=days)
    moved = session.execute(
        select(VoucherItemLine.stock_item, func.sum(VoucherItemLine.qty), func.sum(VoucherItemLine.amount))
        .join(Voucher, Voucher.id == VoucherItemLine.voucher_id)
        .where(
            Voucher.company_id == company_id,
            Voucher.date >= dfrom,
            Voucher.date <= dto,
            Voucher.is_cancelled.is_(False),
        )
        .group_by(VoucherItemLine.stock_item)
    ).all()
    moved_map = {name: (float(q or 0), money(a)) for name, q, a in moved}

    items = session.execute(select(StockItem).where(StockItem.company_id == company_id)).scalars().all()
    fast, dead = [], []
    for i in items:
        qty, amt = moved_map.get(i.name, (0.0, 0.0))
        entry = {
            "item": i.name, "group": i.parent, "uom": i.uom,
            "sold_qty": round(abs(qty), 3), "sold_value": amt,
            "stock_qty": round(float(i.closing_qty or 0), 3),
            "stock_value": money(i.closing_value),
        }
        if abs(qty) > 0:
            fast.append(entry)
        elif float(i.closing_qty or 0) > 0:
            dead.append(entry)
    fast.sort(key=lambda r: r["sold_value"], reverse=True)
    dead.sort(key=lambda r: r["stock_value"], reverse=True)
    return {
        "window_days": days,
        "from": dfrom.isoformat(),
        "to": dto.isoformat(),
        "fast_moving": fast[:limit],
        "dead_stock": dead[:limit],
        "dead_stock_value": money(sum(r["stock_value"] for r in dead)),
    }


# ------------------------------------------------------------------ parties

def parties(
    session: Session,
    company_id: str,
    side: str | None = None,
    search: str | None = None,
    limit: int = 100,
) -> list[dict]:
    roots = DEBTOR_ROOTS if side == "receivable" else CREDITOR_ROOTS if side == "payable" else None
    groups = _group_map(session, company_id)
    ledgers = session.execute(select(Ledger).where(Ledger.company_id == company_id)).scalars().all()
    if roots:
        ledgers = [l for l in ledgers if _under(l.parent, roots, groups)]
    if search:
        s = search.lower()
        ledgers = [l for l in ledgers if s in l.name.lower() or s in (l.phone or "")]
    out = [
        {
            "name": l.name,
            "group": l.parent,
            "balance": money(l.closing_balance),
            "phone": l.phone,
            "email": l.email,
            "gstin": l.gstin,
            "state": l.state,
        }
        for l in ledgers
    ]
    out.sort(key=lambda r: abs(r["balance"]), reverse=True)
    return out[:limit]


def party_360(session: Session, company_id: str, party: str, as_on: date | None = None) -> dict:
    as_on = as_on or date.today()
    ledger = session.execute(
        select(Ledger).where(Ledger.company_id == company_id, Ledger.name == party)
    ).scalar_one_or_none()
    if ledger is None:
        raise NotFound(f"party not found: {party}")

    groups = _group_map(session, company_id)
    is_debtor = _under(ledger.parent, DEBTOR_ROOTS, groups)
    side = "receivable" if is_debtor else "payable"
    ageing = outstanding(session, company_id, as_on, side)
    mine = next((p for p in ageing["parties"] if p["party"] == party), None)

    sales = session.execute(
        select(func.count(), func.coalesce(func.sum(Voucher.amount), 0), func.max(Voucher.date))
        .where(
            Voucher.company_id == company_id,
            Voucher.party_ledger == party,
            Voucher.is_cancelled.is_(False),
            Voucher.date >= as_on - timedelta(days=365),
        )
    ).one()

    last_sale = session.execute(
        select(func.max(Voucher.date)).where(
            Voucher.company_id == company_id,
            Voucher.party_ledger == party,
            Voucher.is_cancelled.is_(False),
        )
    ).scalar()

    top_items = session.execute(
        select(VoucherItemLine.stock_item, func.sum(VoucherItemLine.amount))
        .join(Voucher, Voucher.id == VoucherItemLine.voucher_id)
        .where(Voucher.company_id == company_id, Voucher.party_ledger == party)
        .group_by(VoucherItemLine.stock_item)
        .order_by(func.sum(VoucherItemLine.amount).desc())
        .limit(5)
    ).all()

    recent = session.execute(
        select(Voucher)
        .where(Voucher.company_id == company_id, Voucher.party_ledger == party)
        .order_by(Voucher.date.desc())
        .limit(10)
    ).scalars().all()

    bills, settled = _bill_positions(session, company_id, [party])
    pay_days = []
    for (lname, bill_name), entry in bills.items():
        paid = settled.get((lname, bill_name), 0.0)
        if paid > 0 and entry["date"]:
            pay_days.append(days_between(as_on, entry["date"]))
    avg_payment_days = round(sum(pay_days) / len(pay_days)) if pay_days else None

    visits = session.execute(
        select(Visit).where(Visit.company_id == company_id, Visit.party_ledger == party)
        .order_by(Visit.check_in_at.desc()).limit(5)
    ).scalars().all()
    follow_ups = session.execute(
        select(FollowUp).where(
            FollowUp.company_id == company_id, FollowUp.party_ledger == party, FollowUp.status == "open"
        ).order_by(FollowUp.due_at).limit(10)
    ).scalars().all()

    return {
        "party": ledger.name,
        "group": ledger.parent,
        "phone": ledger.phone,
        "email": ledger.email,
        "gstin": ledger.gstin,
        "state": ledger.state,
        "address": ledger.address,
        "balance": money(ledger.closing_balance),
        "side": side,
        "ageing": mine,
        "sales_12m": money(float(sales[1] or 0)),
        "invoices_12m": int(sales[0] or 0),
        "last_sale_date": last_sale.isoformat() if last_sale else None,
        "days_since_last_sale": days_between(as_on, last_sale) if last_sale else None,
        "avg_payment_days": avg_payment_days,
        "top_items": [{"item": n, "amount": money(a)} for n, a in top_items],
        "recent_vouchers": [_voucher_dict(v, with_detail=False) for v in recent],
        "visits": [
            {
                "id": v.id, "check_in": v.check_in_at.isoformat(),
                "check_out": v.check_out_at.isoformat() if v.check_out_at else None,
                "notes": v.notes, "lat": v.lat, "lng": v.lng,
            }
            for v in visits
        ],
        "follow_ups": [
            {"id": f.id, "due_at": f.due_at.isoformat(), "note": f.note} for f in follow_ups
        ],
    }


def inactive_parties(
    session: Session, company_id: str, days: int = 60, as_on: date | None = None, limit: int = 50
) -> dict:
    as_on = as_on or date.today()
    cutoff = as_on - timedelta(days=days)
    debtors = _ledgers_under(session, company_id, DEBTOR_ROOTS)
    last = dict(
        session.execute(
            select(Voucher.party_ledger, func.max(Voucher.date))
            .where(Voucher.company_id == company_id, Voucher.is_cancelled.is_(False))
            .group_by(Voucher.party_ledger)
        ).all()
    )
    rows = []
    for l in debtors:
        last_sale = last.get(l.name)
        if last_sale is None or last_sale < cutoff:
            rows.append(
                {
                    "party": l.name,
                    "balance": money(l.closing_balance),
                    "last_sale_date": last_sale.isoformat() if last_sale else None,
                    "days_inactive": days_between(as_on, last_sale) if last_sale else None,
                    "phone": l.phone,
                }
            )
    rows.sort(key=lambda r: (r["days_inactive"] or 0), reverse=True)
    return {"window_days": days, "count": len(rows), "parties": rows[:limit]}


def inactive_items(session: Session, company_id: str, days: int = 30, limit: int = 50) -> dict:
    cutoff = date.today() - timedelta(days=days)
    last = dict(
        session.execute(
            select(VoucherItemLine.stock_item, func.max(Voucher.date))
            .join(Voucher, Voucher.id == VoucherItemLine.voucher_id)
            .where(Voucher.company_id == company_id, Voucher.is_cancelled.is_(False))
            .group_by(VoucherItemLine.stock_item)
        ).all()
    )
    items = session.execute(select(StockItem).where(StockItem.company_id == company_id)).scalars().all()
    rows = []
    for i in items:
        last_sold = last.get(i.name)
        if last_sold is None or last_sold < cutoff:
            rows.append(
                {
                    "item": i.name,
                    "group": i.parent,
                    "stock_qty": round(float(i.closing_qty or 0), 3),
                    "stock_value": money(i.closing_value),
                    "last_sold": last_sold.isoformat() if last_sold else None,
                }
            )
    rows.sort(key=lambda r: r["stock_value"], reverse=True)
    return {"window_days": days, "count": len(rows), "items": rows[:limit]}


def orders_pending(session: Session, company_id: str, limit: int = 100) -> dict:
    rows = session.execute(
        select(Voucher)
        .where(
            Voucher.company_id == company_id,
            Voucher.is_cancelled.is_(False),
            or_(func.lower(Voucher.voucher_type).like("%order%")),
        )
        .order_by(Voucher.date.desc())
        .limit(limit)
    ).scalars().all()
    return {
        "count": len(rows),
        "value": money(sum(abs(float(v.amount or 0)) for v in rows)),
        "orders": [_voucher_dict(v, with_detail=False) for v in rows],
    }


def cash_bank(session: Session, company_id: str) -> dict:
    ledgers = _ledgers_under(session, company_id, CASH_ROOTS)
    rows = [
        {"ledger": l.name, "group": l.parent, "balance": money(l.closing_balance)} for l in ledgers
    ]
    rows.sort(key=lambda r: r["balance"], reverse=True)
    return {"total": money(sum(r["balance"] for r in rows)), "accounts": rows}


def expense_analysis(session: Session, company_id: str, dfrom: date, dto: date, limit: int = 30) -> dict:
    rows = session.execute(
        select(VoucherLine.ledger_name, func.sum(VoucherLine.amount), func.count())
        .join(Voucher, Voucher.id == VoucherLine.voucher_id)
        .where(
            Voucher.company_id == company_id,
            Voucher.date >= dfrom,
            Voucher.date <= dto,
            Voucher.is_cancelled.is_(False),
            VoucherLine.is_debit.is_(True),
        )
        .group_by(VoucherLine.ledger_name)
        .order_by(func.sum(VoucherLine.amount).desc())
        .limit(limit)
    ).all()
    groups = _group_map(session, company_id)
    parent_of = {
        l.name: l.parent
        for l in session.execute(select(Ledger).where(Ledger.company_id == company_id)).scalars()
    }
    out = []
    for name, amount, count in rows:
        parent = parent_of.get(name)
        ancestors = list(group_ancestors(parent, groups)) if parent else []
        if any(a in ("Direct Expenses", "Indirect Expenses", "Expenses (Direct)", "Expenses (Indirect)") for a in ancestors) or (
            parent and "expense" in parent.lower()
        ):
            out.append({"ledger": name, "amount": money(amount), "entries": count, "group": parent})
    out.sort(key=lambda r: r["amount"], reverse=True)
    return {"from": dfrom.isoformat(), "to": dto.isoformat(), "total": money(sum(r["amount"] for r in out)), "ledgers": out[:limit]}
