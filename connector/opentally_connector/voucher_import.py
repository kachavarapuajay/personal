"""Build Tally import XML for vouchers and masters created on the phone.

Sign convention in Tally XML imports:
  ISDEEMEDPOSITIVE = Yes  -> debit   (AMOUNT is written negative)
  ISDEEMEDPOSITIVE = No   -> credit  (AMOUNT is written positive)
"""
from __future__ import annotations

from datetime import date
from xml.sax.saxutils import escape, quoteattr

VOUCHER_TYPES = {
    "sales_order": "Sales Order",
    "sales_invoice": "Sales",
    "purchase_order": "Purchase Order",
    "purchase_invoice": "Purchase",
    "receipt": "Receipt",
    "payment": "Payment",
    "journal": "Journal",
    "delivery_note": "Delivery Note",
    "receipt_note": "Receipt Note",
}

OUTWARD_KINDS = {"sales_invoice", "sales_order", "delivery_note"}
INWARD_KINDS = {"purchase_invoice", "purchase_order", "receipt_note"}
ITEM_KINDS = OUTWARD_KINDS | INWARD_KINDS


class VoucherBuildError(ValueError):
    pass


def _d(value: str | date | None) -> str:
    if isinstance(value, date):
        return value.strftime("%Y%m%d")
    if not value:
        return date.today().strftime("%Y%m%d")
    text = str(value)[:10]
    parts = text.split("-")
    if len(parts) == 3 and len(parts[0]) == 4:
        return "".join(parts)
    return date.today().strftime("%Y%m%d")


def _money(value: float) -> str:
    return f"{abs(float(value)):.2f}"


def _ledger_entry(ledger: str, amount: float, debit: bool, *, is_party: bool = False) -> str:
    sign = -1 if debit else 1
    return (
        "<ALLLEDGERENTRIES.LIST>"
        f"<LEDGERNAME>{escape(ledger)}</LEDGERNAME>"
        f"<ISDEEMEDPOSITIVE>{'Yes' if debit else 'No'}</ISDEEMEDPOSITIVE>"
        f"<AMOUNT>{sign * abs(float(amount)):.2f}</AMOUNT>"
        f"{'<ISPARTYLEDGER>Yes</ISPARTYLEDGER>' if is_party else ''}"
        "</ALLLEDGERENTRIES.LIST>"
    )


def _inventory_entry(item: dict, outward: bool) -> str:
    qty = float(item.get("qty") or 0)
    rate = float(item.get("rate") or 0)
    amount = abs(float(item.get("amount") or qty * rate))
    uom = item.get("uom") or "Nos"
    signed = -amount if outward else amount
    godown = item.get("godown")
    godown_tag = f"<GODOWNNAME>{escape(str(godown))}</GODOWNNAME>" if godown else ""
    return (
        "<ALLINVENTORYENTRIES.LIST>"
        f"<STOCKITEMNAME>{escape(str(item.get('item')))}</STOCKITEMNAME>"
        "<ISDEEMEDPOSITIVE>No</ISDEEMEDPOSITIVE>"
        f"<RATE>{rate:.2f}/{escape(str(uom))}</RATE>"
        f"<AMOUNT>{signed:.2f}</AMOUNT>"
        f"<ACTUALQTY>{qty:g} {escape(str(uom))}</ACTUALQTY>"
        f"<BILLEDQTY>{qty:g} {escape(str(uom))}</BILLEDQTY>"
        f"{godown_tag}"
        "</ALLINVENTORYENTRIES.LIST>"
    )


def _bill_allocations(bills: list[dict], *, default_type: str = "New Ref") -> str:
    out = []
    for bill in bills or []:
        name = bill.get("bill") or bill.get("bill_name") or bill.get("name")
        if not name:
            continue
        amount = abs(float(bill.get("amount") or 0))
        out.append(
            "<BILLALLOCATIONS.LIST>"
            f"<NAME>{escape(str(name))}</NAME>"
            f"<BILLTYPE>{escape(str(bill.get('type') or bill.get('bill_type') or default_type))}</BILLTYPE>"
            f"<AMOUNT>{-amount:.2f}</AMOUNT>"
            "</BILLALLOCATIONS.LIST>"
        )
    return "".join(out)


def build_voucher(kind: str, payload: dict, company: str | None = None) -> str:
    """Return the TALLYMESSAGE XML for one outbox entry (voucher or master)."""
    if kind == "ledger_create":
        return _ledger_master(payload)
    if kind == "item_create":
        return _item_master(payload)
    if kind not in VOUCHER_TYPES:
        raise VoucherBuildError(f"unsupported entry kind: {kind}")

    vchtype = payload.get("voucher_type") or VOUCHER_TYPES[kind]
    party = payload.get("party")
    narration = payload.get("narration") or ""
    number = payload.get("number") or ""
    items = payload.get("items") or []
    taxes = payload.get("taxes") or []

    inventory = ""
    ledger_entries = ""
    bill_block = ""

    if kind in ITEM_KINDS:
        if not party:
            raise VoucherBuildError("party is required")
        if not items:
            raise VoucherBuildError("at least one item is required")
        outward = kind in OUTWARD_KINDS
        item_total = 0.0
        for item in items:
            qty = float(item.get("qty") or 0)
            rate = float(item.get("rate") or 0)
            amount = float(item.get("amount") or qty * rate)
            item_total += amount
            inventory += _inventory_entry({**item, "amount": amount}, outward)
        tax_total = sum(abs(float(t.get("amount") or 0)) for t in taxes)
        total = item_total + tax_total
        revenue_ledger = payload.get("revenue_ledger") or ("Sales" if outward else "Purchase")
        ledger_entries += _ledger_entry(party, total, debit=outward, is_party=True)
        ledger_entries += _ledger_entry(revenue_ledger, item_total, debit=not outward)
        for tax in taxes:
            if not tax.get("ledger"):
                continue
            ledger_entries += _ledger_entry(
                tax["ledger"], abs(float(tax.get("amount") or 0)), debit=not outward
            )
        bill_block = _bill_allocations(
            payload.get("bills") or [{"bill": number or f"{kind}-{payload.get('date')}", "amount": total}]
        )
    elif kind in ("receipt", "payment"):
        amount = float(payload.get("amount") or 0)
        if amount <= 0:
            raise VoucherBuildError("amount must be greater than zero")
        if not party:
            raise VoucherBuildError("party is required")
        bank = payload.get("bank_ledger") or payload.get("mode") or "Cash"
        if kind == "receipt":
            ledger_entries += _ledger_entry(bank, amount, debit=True)
            ledger_entries += _ledger_entry(party, amount, debit=False, is_party=True)
            bill_block = _bill_allocations(payload.get("bills") or [], default_type="Agst Ref")
        else:
            ledger_entries += _ledger_entry(party, amount, debit=True, is_party=True)
            ledger_entries += _ledger_entry(bank, amount, debit=False)
            bill_block = _bill_allocations(payload.get("bills") or [], default_type="Agst Ref")
    elif kind == "journal":
        lines = payload.get("lines") or []
        if len(lines) < 2:
            raise VoucherBuildError("journal needs at least two lines")
        for line in lines:
            ledger_entries += _ledger_entry(
                line.get("ledger") or line.get("ledger_name"),
                abs(float(line.get("amount") or 0)),
                debit=bool(line.get("is_debit")),
            )
    else:  # pragma: no cover - guarded by VOUCHER_TYPES
        raise VoucherBuildError(f"unsupported entry kind: {kind}")

    view = "Invoice Voucher View" if kind in ITEM_KINDS else "Accounting Voucher View"
    number_tag = f"<VOUCHERNUMBER>{escape(number)}</VOUCHERNUMBER>" if number else ""
    reference_tag = ""
    if payload.get("reference"):
        reference_tag = f"<REFERENCE>{escape(str(payload['reference']))}</REFERENCE>"
    party_tag = f"<PARTYLEDGERNAME>{escape(str(party))}</PARTYLEDGERNAME>" if party else ""
    narration_tag = f"<NARRATION>{escape(narration)}</NARRATION>" if narration else ""
    body = (
        f'<VOUCHER VCHTYPE={quoteattr(vchtype)} ACTION="Create" OBJVIEW="Invoice Voucher View">'
        f"<DATE>{_d(payload.get('date'))}</DATE>"
        f"<EFFECTIVEDATE>{_d(payload.get('date'))}</EFFECTIVEDATE>"
        f"<VOUCHERTYPENAME>{escape(vchtype)}</VOUCHERTYPENAME>"
        f"{number_tag}{reference_tag}{party_tag}"
        f"<PERSISTEDVIEW>{view}</PERSISTEDVIEW>"
        f"{narration_tag}"
        f"{ledger_entries}{inventory}{bill_block}"
        "</VOUCHER>"
    )
    return f'<TALLYMESSAGE xmlns:UDF="TallyUDF">{body}</TALLYMESSAGE>'


def _ledger_master(payload: dict) -> str:
    name = payload.get("name")
    if not name:
        raise VoucherBuildError("ledger name is required")
    parent = payload.get("parent") or "Sundry Debtors"
    extra = ""
    if payload.get("gstin"):
        extra += f"<PARTYGSTIN>{escape(str(payload['gstin']))}</PARTYGSTIN>"
        extra += "<GSTREGISTRATIONTYPE>Regular</GSTREGISTRATIONTYPE>"
    if payload.get("phone"):
        extra += f"<LEDGERPHONE>{escape(str(payload['phone']))}</LEDGERPHONE>"
    if payload.get("email"):
        extra += f"<EMAIL>{escape(str(payload['email']))}</EMAIL>"
    if payload.get("opening_balance"):
        extra += f"<OPENINGBALANCE>{float(payload['opening_balance']):.2f}</OPENINGBALANCE>"
    return (
        '<TALLYMESSAGE xmlns:UDF="TallyUDF">'
        f'<LEDGER NAME={quoteattr(str(name))} ACTION="Create">'
        f"<PARENT>{escape(str(parent))}</PARENT>"
        f"{extra}"
        "</LEDGER></TALLYMESSAGE>"
    )


def _item_master(payload: dict) -> str:
    name = payload.get("name")
    if not name:
        raise VoucherBuildError("item name is required")
    uom = payload.get("uom") or "Nos"
    extra = ""
    if payload.get("hsn"):
        extra += f"<HSNCODE>{escape(str(payload['hsn']))}</HSNCODE>"
    if payload.get("gst_rate") is not None:
        extra += f"<GSTRATE>{float(payload['gst_rate']):g}</GSTRATE>"
    return (
        '<TALLYMESSAGE xmlns:UDF="TallyUDF">'
        f'<STOCKITEM NAME={quoteattr(str(name))} ACTION="Create">'
        f"<PARENT>{escape(str(payload.get('parent') or 'Primary'))}</PARENT>"
        f"<BASEUNITS>{escape(str(uom))}</BASEUNITS>"
        f"{extra}"
        "</STOCKITEM></TALLYMESSAGE>"
    )


def is_master(kind: str) -> bool:
    return kind in ("ledger_create", "item_create")
