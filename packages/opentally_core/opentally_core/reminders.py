"""Reminder text and share links, shared by the backend and the LAN server."""
from __future__ import annotations

from datetime import date
from urllib.parse import quote

TEMPLATE = (
    "Dear {party},\n\n"
    "This is a gentle reminder from {company}.\n"
    "Outstanding as on {as_on}: Rs {amount}\n"
    "{bill_lines}\n"
    "{bank_block}"
    "Kindly arrange payment at the earliest.\n\n"
    "Thank you,\n{company}"
)


def build_message(
    *,
    company_name: str,
    party_name: str,
    amount: float,
    as_on: date,
    bills: list[dict] | None = None,
    include_bills: bool = True,
    bank_details: str | None = None,
) -> str:
    bill_lines = ""
    if include_bills and bills:
        rows = "\n".join(
            f"  - {b['bill']} dated {b['date']}: Rs {float(b['amount']):,.2f} ({b['days']} days)"
            for b in bills
        )
        bill_lines = "Pending bills:\n" + rows + "\n\n"
    bank_block = f"Bank details:\n{bank_details}\n\n" if bank_details else ""
    return TEMPLATE.format(
        party=party_name,
        company=company_name,
        as_on=as_on.strftime("%d-%b-%Y"),
        amount=f"{float(amount):,.2f}",
        bill_lines=bill_lines,
        bank_block=bank_block,
    )


def share_links(*, channel: str, phone: str | None, email: str | None, text: str) -> dict:
    links: dict[str, str] = {"text": text}
    if phone:
        digits = "".join(c for c in phone if c.isdigit())
        if len(digits) == 10:
            digits = "91" + digits
        links["whatsapp"] = f"https://wa.me/{digits}?text={quote(text)}"
        links["sms"] = f"sms:{digits}?body={quote(text)}"
    if email:
        links["email"] = f"mailto:{email}?subject={quote('Payment reminder')}&body={quote(text)}"
    return links
