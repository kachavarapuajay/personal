"""Tally Prime XML request builders.

Everything Tally needs is in the ENVELOPE: a HEADER naming the request type and
a BODY describing what to export or import. We define the collections inline so
the connector works on any Tally company without installing a TDL file.
"""
from __future__ import annotations

from datetime import date
from xml.sax.saxutils import escape

SYS_XML = "$$SysName:XML"


def _d(day: date | None) -> str:
    return day.strftime("%Y%m%d") if day else ""


def _static(company: str | None, dfrom: date | None = None, dto: date | None = None) -> str:
    parts = [f"<SVEXPORTFORMAT>{SYS_XML}</SVEXPORTFORMAT>"]
    if company:
        parts.append(f"<SVCURRENTCOMPANY>{escape(company)}</SVCURRENTCOMPANY>")
    if dfrom:
        parts.append(f"<SVFROMDATE>{_d(dfrom)}</SVFROMDATE>")
    if dto:
        parts.append(f"<SVTODATE>{_d(dto)}</SVTODATE>")
    return "".join(parts)


def export_collection(
    collection: str,
    tdl_message: str,
    company: str | None = None,
    dfrom: date | None = None,
    dto: date | None = None,
) -> str:
    return (
        "<ENVELOPE>"
        "<HEADER><VERSION>1</VERSION><TALLYREQUEST>Export</TALLYREQUEST>"
        f"<TYPE>Collection</TYPE><ID>{collection}</ID></HEADER>"
        "<BODY><DESC>"
        f"<STATICVARIABLES>{_static(company, dfrom, dto)}</STATICVARIABLES>"
        f"<TDL><TDLMESSAGE>{tdl_message}</TDLMESSAGE></TDL>"
        "</DESC></BODY></ENVELOPE>"
    )


def license_info_request() -> str:
    """Tiny request used to check the gateway is alive (Tally answers it fast)."""
    return (
        "<ENVELOPE><HEADER><VERSION>1</VERSION>"
        "<TALLYREQUEST>Export</TALLYREQUEST><TYPE>Function</TYPE>"
        "<ID>$$LicenseInfo</ID></HEADER>"
        "<BODY><DESC><FUNCPARAMLIST><PARAM>$$SysName:XML</PARAM>"
        "</FUNCPARAMLIST></DESC></BODY></ENVELOPE>"
    )


def master_request(
    collection: str,
    master_type: str,
    company: str | None,
    dfrom: date | None = None,
    dto: date | None = None,
    alter_id_gt: int = 0,
) -> str:
    """Export a master list using Tally's own two-collection idiom.

    A base collection picks the type and the filter; a derived collection with
    <FETCH>*</FETCH> returns every field. Asking for "*" means a field that
    does not exist in this Tally build can never stall the request, which is
    what happens when fields are listed by name.
    """
    tdl_filter = ""
    filt = ""
    if alter_id_gt:
        name = f"{collection.replace(' ', '')}Filter"
        tdl_filter = (
            f'<SYSTEM TYPE="Formulae" NAME="{name}">'
            f"$AlterID &gt; {int(alter_id_gt)}</SYSTEM>"
        )
        filt = f"<FILTER>{name}</FILTER>"

    base = (
        f'<COLLECTION NAME="{collection}" ISMODIFY="No">'
        f"<TYPE>{master_type}</TYPE>{filt}</COLLECTION>"
    )
    details = (
        f'<COLLECTION NAME="{collection} Details" ISMODIFY="No">'
        f"<SOURCECOLLECTION>{collection}</SOURCECOLLECTION>"
        "<FETCH>*</FETCH></COLLECTION>"
    )
    return export_collection(
        f"{collection} Details", base + details + tdl_filter, company, dfrom, dto
    )


def companies_request() -> str:
    tdl = (
        '<COLLECTION NAME="OpenTallyCompanies" ISMODIFY="No">'
        "<TYPE>Company</TYPE>"
        "<NATIVEMETHOD>Name</NATIVEMETHOD><NATIVEMETHOD>StartingFrom</NATIVEMETHOD>"
        "<NATIVEMETHOD>GSTRegistrationNumber</NATIVEMETHOD>"
        "</COLLECTION>"
    )
    return export_collection("OpenTallyCompanies", tdl)


def companies_request_fallback() -> str:
    """The built-in report form — some TallyPrime builds reject the collection one."""
    return (
        "<ENVELOPE><HEADER><VERSION>1</VERSION>"
        "<TALLYREQUEST>Export Data</TALLYREQUEST><TYPE>Data</TYPE>"
        "<ID>List of Companies</ID></HEADER>"
        "<BODY><DESC><STATICVARIABLES>"
        f"<SVEXPORTFORMAT>{SYS_XML}</SVEXPORTFORMAT>"
        "</STATICVARIABLES></DESC></BODY></ENVELOPE>"
    )


def ledger_groups_request(company: str | None) -> str:
    tdl = (
        '<COLLECTION NAME="OpenTallyGroups" ISMODIFY="No">'
        "<TYPE>Group</TYPE><NATIVEMETHOD>Name</NATIVEMETHOD>"
        "<NATIVEMETHOD>Parent</NATIVEMETHOD><NATIVEMETHOD>GUID</NATIVEMETHOD>"
        "</COLLECTION>"
    )
    return export_collection("OpenTallyGroups", tdl, company)


def ledgers_request(company: str | None, dfrom: date, dto: date, alter_id_gt: int = 0) -> str:
    return master_request("OpenTallyLedgers", "Ledger", company, dfrom, dto, alter_id_gt)


def stock_groups_request(company: str | None) -> str:
    return master_request("OpenTallyStockGroups", "StockGroup", company)


def stock_items_request(company: str | None, dfrom: date, dto: date, alter_id_gt: int = 0) -> str:
    return master_request("OpenTallyStockItems", "StockItem", company, dfrom, dto, alter_id_gt)


def vouchers_request(company: str | None, dfrom: date, dto: date, alter_id_gt: int = 0) -> str:
    return master_request("OpenTallyVouchers", "Voucher", company, dfrom, dto, alter_id_gt)


# ------------------------------------------------------------------ imports

def import_masters(company: str | None, masters_xml: str) -> str:
    return (
        "<ENVELOPE><HEADER><VERSION>1</VERSION><TALLYREQUEST>Import Data</TALLYREQUEST>"
        "</HEADER><BODY><IMPORTDATA><REQUESTDESC>"
        "<REPORTNAME>All Masters</REPORTNAME>"
        f"<STATICVARIABLES>{_static(company)}</STATICVARIABLES>"
        "</REQUESTDESC><REQUESTDATA>"
        f'{masters_xml}'
        "</REQUESTDATA></IMPORTDATA></BODY></ENVELOPE>"
    )


def import_vouchers(company: str | None, vouchers_xml: str) -> str:
    return (
        "<ENVELOPE><HEADER><VERSION>1</VERSION><TALLYREQUEST>Import Data</TALLYREQUEST>"
        "</HEADER><BODY><IMPORTDATA><REQUESTDESC>"
        "<REPORTNAME>Vouchers</REPORTNAME>"
        f"<STATICVARIABLES>{_static(company)}</STATICVARIABLES>"
        "</REQUESTDESC><REQUESTDATA>"
        f"{vouchers_xml}"
        "</REQUESTDATA></IMPORTDATA></BODY></ENVELOPE>"
    )
