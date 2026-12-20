"""Safe parser for standard Tally Prime / ERP 9 XML exports.

Tally exports sometimes contain invalid XML 1.0 character references (e.g. `&#4;`)
and raw control characters. We strip them before parsing so ElementTree never fails
on standard Tally control prefixes like `\x04 Primary`.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET

from windseal_core.adapters.tally.models import (
    TallyEnvelope,
    TallyLedger,
    TallyStockItem,
    TallyVoucher,
    TallyVoucherLine,
)

# Remove forbidden XML 1.0 numeric char refs (&#0;..&#8;, &#11;..&#12;, &#14;..&#31;)
_BAD_CHAR_REF_RE = re.compile(r"&#(?:0?[0-8]|1[124-9]|2[0-9]|3[01]|x(?:0?[0-8bceBCE]|1[0-9a-fA-F]));")
_BAD_CTRL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
_QTY_NUM_RE = re.compile(r"[-+]?\d+(?:\.\d+)?")
# Tally exports often emit <UDF:FIELD> without declaring xmlns:UDF on <ENVELOPE>.
_UDF_TAG_RE = re.compile(r"<(/?)UDF:([A-Za-z0-9_.-]+)")


def sanitize_tally_xml(xml_text: str) -> str:
    """Strip invalid XML 1.0 control characters and normalize unbound `UDF:` tags."""
    cleaned = _BAD_CHAR_REF_RE.sub("", xml_text)
    cleaned = _BAD_CTRL_RE.sub("", cleaned)
    return _UDF_TAG_RE.sub(r"<\1UDF__\2", cleaned)


def _text(elem: ET.Element | None, tag: str, default: str = "") -> str:
    if elem is None:
        return default
    child = elem.find(tag)
    if child is None or child.text is None:
        return default
    return child.text.strip()


def _to_int(val: str, default: int = 0) -> int:
    try:
        return int(float(val)) if val else default
    except (TypeError, ValueError):
        return default


def _to_float(val: str, default: float = 0.0) -> float:
    if not val:
        return default
    # Tally rates look like "125.00/Nos" and quantities like "10 Nos"
    m = _QTY_NUM_RE.search(val.replace(",", ""))
    if not m:
        return default
    try:
        return float(m.group(0))
    except ValueError:
        return default


def _parse_uom(val: str) -> str:
    if not val:
        return ""
    parts = val.strip().split()
    return parts[-1] if len(parts) > 1 else ""


def _parse_tally_date(val: str) -> str:
    """Convert Tally `YYYYMMDD` date strings to ISO `YYYY-MM-DD`."""
    digits = re.sub(r"\D", "", val or "")
    if len(digits) == 8:
        return f"{digits[0:4]}-{digits[4:6]}-{digits[6:8]}"
    return val or ""


def _extract_udfs(elem: ET.Element) -> dict[str, str]:
    """Capture any company-specific `UDF:*` or custom `*.UDF` scalar tags verbatim."""
    udfs: dict[str, str] = {}
    for child in elem:
        tag = child.tag
        if tag.startswith("UDF__"):
            if child.text and child.text.strip():
                udfs[f"UDF:{tag[5:]}"] = child.text.strip()
        elif tag.startswith("UDF:") or tag.endswith(".UDF"):
            if child.text and child.text.strip():
                udfs[tag] = child.text.strip()
    return udfs


def _parse_ledger(elem: ET.Element, company: str) -> TallyLedger | None:
    guid = _text(elem, "GUID")
    name = _text(elem, "NAME") or elem.attrib.get("NAME", "").strip()
    if not guid or not name:
        return None
    addr_lines = [a.text.strip() for a in elem.findall(".//ADDRESS") if a.text and a.text.strip()]
    return TallyLedger(
        guid=guid,
        alter_id=_to_int(_text(elem, "ALTERID")),
        name=name,
        parent_group=_text(elem, "PARENT"),
        company=company,
        gstin=_text(elem, "PARTYGSTIN") or _text(elem, "GSTIN"),
        state=_text(elem, "LEDSTATENAME") or _text(elem, "STATENAME"),
        opening_balance=_to_float(_text(elem, "OPENINGBALANCE")),
        email=_text(elem, "EMAIL"),
        phone=_text(elem, "LEDGERPHONE") or _text(elem, "LEDGERMOBILE"),
        address=", ".join(addr_lines),
        raw_udfs=_extract_udfs(elem),
    )


def _parse_stock_item(elem: ET.Element, company: str) -> TallyStockItem | None:
    guid = _text(elem, "GUID")
    name = _text(elem, "NAME") or elem.attrib.get("NAME", "").strip()
    if not guid or not name:
        return None
    return TallyStockItem(
        guid=guid,
        alter_id=_to_int(_text(elem, "ALTERID")),
        name=name,
        parent_group=_text(elem, "PARENT"),
        company=company,
        base_unit=_text(elem, "BASEUNITS", default="Nos") or "Nos",
        hsn_code=_text(elem, "HSNCODE"),
        opening_balance=_to_float(_text(elem, "OPENINGBALANCE")),
        opening_rate=_to_float(_text(elem, "OPENINGRATE")),
        raw_udfs=_extract_udfs(elem),
    )


def _parse_voucher(elem: ET.Element, company: str) -> TallyVoucher | None:
    guid = _text(elem, "GUID")
    vtype = _text(elem, "VOUCHERTYPENAME") or elem.attrib.get("VCHTYPE", "").strip()
    if not guid or not vtype:
        return None

    ledger_lines: list[TallyVoucherLine] = []
    for le in elem.findall("ALLLEDGERENTRIES.LIST") + elem.findall("LEDGERENTRIES.LIST"):
        ledger_name = _text(le, "LEDGERNAME")
        if not ledger_name:
            continue
        ledger_lines.append(
            TallyVoucherLine(
                ledger_name=ledger_name,
                amount=_to_float(_text(le, "AMOUNT")),
                is_deemed_positive=_text(le, "ISDEEMEDPOSITIVE").lower() == "yes",
            )
        )

    inv_lines: list[TallyVoucherLine] = []
    for ie in elem.findall("ALLINVENTORYENTRIES.LIST") + elem.findall("INVENTORYENTRIES.LIST"):
        item_name = _text(ie, "STOCKITEMNAME")
        if not item_name:
            continue
        qty_raw = _text(ie, "BILLEDQTY") or _text(ie, "ACTUALQTY")
        inv_lines.append(
            TallyVoucherLine(
                ledger_name=_text(ie, "LEDGERNAME"),
                amount=_to_float(_text(ie, "AMOUNT")),
                is_deemed_positive=_text(ie, "ISDEEMEDPOSITIVE").lower() == "yes",
                stock_item_name=item_name,
                billed_qty=_to_float(qty_raw),
                rate=_to_float(_text(ie, "RATE")),
                uom=_parse_uom(qty_raw),
            )
        )

    party = _text(elem, "PARTYLEDGERNAME") or _text(elem, "PARTYNAME")
    # Derive total from party ledger line if present, else sum positive lines.
    total_amount = 0.0
    if party:
        for ll in ledger_lines:
            if ll.ledger_name == party:
                total_amount = abs(ll.amount)
                break
    if total_amount == 0.0 and ledger_lines:
        total_amount = round(sum(abs(ll.amount) for ll in ledger_lines) / 2.0, 4)

    return TallyVoucher(
        guid=guid,
        alter_id=_to_int(_text(elem, "ALTERID")),
        voucher_type=vtype,
        voucher_number=_text(elem, "VOUCHERNUMBER"),
        date=_parse_tally_date(_text(elem, "DATE")),
        company=company,
        party_ledger_name=party,
        total_amount=total_amount,
        narration=_text(elem, "NARRATION"),
        reference=_text(elem, "REFERENCE"),
        is_cancelled=_text(elem, "ISCANCELLED").lower() == "yes",
        ledger_lines=tuple(ledger_lines),
        inventory_lines=tuple(inv_lines),
        raw_udfs=_extract_udfs(elem),
    )


def parse_tally_xml(xml_text: str) -> TallyEnvelope:
    """Parse a Tally XML envelope into typed domain models."""
    cleaned = sanitize_tally_xml(xml_text)
    root = ET.fromstring(cleaned)

    company = _text(root.find(".//STATICVARIABLES"), "SVCURRENTCOMPANY")
    ledgers: list[TallyLedger] = []
    stock_items: list[TallyStockItem] = []
    vouchers: list[TallyVoucher] = []
    max_alter_id = 0

    for elem in root.iter("LEDGER"):
        item = _parse_ledger(elem, company)
        if item:
            ledgers.append(item)
            max_alter_id = max(max_alter_id, item.alter_id)

    for elem in root.iter("STOCKITEM"):
        item = _parse_stock_item(elem, company)
        if item:
            stock_items.append(item)
            max_alter_id = max(max_alter_id, item.alter_id)

    for elem in root.iter("VOUCHER"):
        item = _parse_voucher(elem, company)
        if item:
            vouchers.append(item)
            max_alter_id = max(max_alter_id, item.alter_id)

    return TallyEnvelope(
        company=company,
        max_alter_id=max_alter_id,
        ledgers=tuple(ledgers),
        stock_items=tuple(stock_items),
        vouchers=tuple(vouchers),
    )
