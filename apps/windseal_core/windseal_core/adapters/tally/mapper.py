"""Pluggable mapper from standard Tally models to ERPNext DocType payloads.

Company-specific ledger names, GST templates, voucher types, and UDFs are injected
from `Windseal Tally Mapping` rows rather than hardcoded, so the base works before
the business hands over its final Tally schema.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from windseal_core.adapters.tally.models import TallyLedger, TallyStockItem, TallyVoucher

DEFAULT_VOUCHER_TYPE_MAP: dict[str, str] = {
    "Sales": "Sales Invoice",
    "Tax Invoice": "Sales Invoice",
    "Credit Note": "Sales Invoice",
    "Purchase": "Purchase Invoice",
    "Debit Note": "Purchase Invoice",
    "Receipt": "Payment Entry",
    "Payment": "Payment Entry",
    "Journal": "Journal Entry",
    "Contra": "Journal Entry",
}

DEFAULT_PARTY_GROUP_MAP: dict[str, str] = {
    "Sundry Debtors": "Customer",
    "Sundry Creditors": "Supplier",
}


@dataclass
class MappingRule:
    mapping_type: str
    tally_name: str
    erp_doctype: str
    erp_name: str
    tally_company: str = "*"
    transform_config: dict[str, Any] = field(default_factory=dict)


class TallyMapper:
    """Stateless mapper configured by optional DB-backed `MappingRule` overrides."""

    def __init__(self, rules: list[MappingRule] | None = None, default_company: str = "") -> None:
        self.rules = rules or []
        self.default_company = default_company
        self._index: dict[tuple[str, str], MappingRule] = {}
        for r in self.rules:
            self._index[(r.mapping_type, r.tally_name.lower())] = r

    def _lookup(self, mapping_type: str, tally_name: str) -> MappingRule | None:
        return self._index.get((mapping_type, (tally_name or "").strip().lower()))

    def resolve_master_doctype(self, ledger: TallyLedger) -> str | None:
        rule = self._lookup("Party Group", ledger.parent_group) or self._lookup("Ledger", ledger.name)
        if rule and rule.erp_doctype in ("Customer", "Supplier"):
            return rule.erp_doctype
        return DEFAULT_PARTY_GROUP_MAP.get(ledger.parent_group.strip())

    def resolve_voucher_doctype(self, voucher_type: str) -> str | None:
        rule = self._lookup("Voucher Type", voucher_type)
        if rule:
            return rule.erp_doctype
        return DEFAULT_VOUCHER_TYPE_MAP.get((voucher_type or "").strip())

    def resolve_udf_fields(self, raw_udfs: dict[str, Any]) -> dict[str, Any]:
        """Map any company-specific Tally UDF tags using `UDF Field` mapping rules."""
        out: dict[str, Any] = {}
        for tag, value in (raw_udfs or {}).items():
            rule = self._lookup("UDF Field", tag)
            if rule and rule.erp_name:
                out[rule.erp_name] = value
        return out

    def map_ledger_to_party(self, ledger: TallyLedger) -> tuple[str, dict[str, Any]] | None:
        doctype = self.resolve_master_doctype(ledger)
        if not doctype:
            return None

        sync_meta = {
            "tally_guid": ledger.guid,
            "tally_source": ledger.company or self.default_company,
            "tally_alter_id": ledger.alter_id,
            "sync_state": "Synced",
            "tally_soft_deleted": 0,
        }
        if doctype == "Customer":
            payload: dict[str, Any] = {
                "doctype": "Customer",
                "customer_name": ledger.name,
                "customer_type": "Company",
                "gstin": ledger.gstin,
                "email_id": ledger.email,
                "mobile_no": ledger.phone,
                **sync_meta,
            }
        else:
            payload = {
                "doctype": "Supplier",
                "supplier_name": ledger.name,
                "supplier_type": "Company",
                "gstin": ledger.gstin,
                "email_id": ledger.email,
                "mobile_no": ledger.phone,
                **sync_meta,
            }
        payload.update(self.resolve_udf_fields(ledger.raw_udfs))
        return doctype, payload

    def map_stock_item(self, item: TallyStockItem) -> dict[str, Any]:
        uom_rule = self._lookup("UOM", item.base_unit)
        uom = uom_rule.erp_name if uom_rule else (item.base_unit or "Nos")

        group_rule = self._lookup("Stock Group", item.parent_group)
        item_group = group_rule.erp_name if group_rule else "All Item Groups"

        payload: dict[str, Any] = {
            "doctype": "Item",
            "item_code": item.name,
            "item_name": item.name,
            "item_group": item_group,
            "stock_uom": uom,
            "is_stock_item": 1,
            "gst_hsn_code": item.hsn_code,
            "standard_rate": item.opening_rate,
            "tally_guid": item.guid,
            "tally_source": item.company or self.default_company,
            "tally_alter_id": item.alter_id,
            "sync_state": "Synced",
            "tally_soft_deleted": 0,
        }
        payload.update(self.resolve_udf_fields(item.raw_udfs))
        return payload

    def map_voucher(self, voucher: TallyVoucher) -> tuple[str, dict[str, Any]] | None:
        doctype = self.resolve_voucher_doctype(voucher.voucher_type)
        if not doctype:
            return None

        sync_meta: dict[str, Any] = {
            "tally_guid": voucher.guid,
            "tally_source": voucher.company or self.default_company,
            "tally_alter_id": voucher.alter_id,
            "tally_total_amount": voucher.total_amount,
            "sync_state": "Synced",
            "tally_soft_deleted": 1 if voucher.is_cancelled else 0,
        }

        if doctype == "Sales Invoice":
            payload: dict[str, Any] = {
                "doctype": "Sales Invoice",
                "company": self.default_company or voucher.company,
                "customer": voucher.party_ledger_name,
                "posting_date": voucher.date,
                "set_posting_time": 1,
                "is_return": 1 if voucher.voucher_type.strip().lower() == "credit note" else 0,
                "remarks": voucher.narration or f"Tally #{voucher.voucher_number}",
                "items": [
                    {
                        "item_code": ln.stock_item_name,
                        "qty": abs(ln.billed_qty) or 1.0,
                        "rate": abs(ln.rate) or abs(ln.amount),
                        "uom": (self._lookup("UOM", ln.uom).erp_name if self._lookup("UOM", ln.uom) else (ln.uom or "Nos")),
                    }
                    for ln in voucher.inventory_lines
                ],
                **sync_meta,
            }
        elif doctype == "Purchase Invoice":
            payload = {
                "doctype": "Purchase Invoice",
                "company": self.default_company or voucher.company,
                "supplier": voucher.party_ledger_name,
                "posting_date": voucher.date,
                "set_posting_time": 1,
                "bill_no": voucher.reference or voucher.voucher_number,
                "is_return": 1 if voucher.voucher_type.strip().lower() == "debit note" else 0,
                "remarks": voucher.narration or f"Tally #{voucher.voucher_number}",
                "items": [
                    {
                        "item_code": ln.stock_item_name,
                        "qty": abs(ln.billed_qty) or 1.0,
                        "rate": abs(ln.rate) or abs(ln.amount),
                        "uom": (self._lookup("UOM", ln.uom).erp_name if self._lookup("UOM", ln.uom) else (ln.uom or "Nos")),
                    }
                    for ln in voucher.inventory_lines
                ],
                **sync_meta,
            }
        elif doctype == "Payment Entry":
            payment_type = "Receive" if voucher.voucher_type.strip().lower() == "receipt" else "Pay"
            party_type = "Customer" if payment_type == "Receive" else "Supplier"
            payload = {
                "doctype": "Payment Entry",
                "company": self.default_company or voucher.company,
                "payment_type": payment_type,
                "posting_date": voucher.date,
                "party_type": party_type,
                "party": voucher.party_ledger_name,
                "paid_amount": voucher.total_amount,
                "received_amount": voucher.total_amount,
                "reference_no": voucher.reference or voucher.voucher_number,
                "reference_date": voucher.date,
                "remarks": voucher.narration or f"Tally #{voucher.voucher_number}",
                **sync_meta,
            }
        else:
            accounts = []
            for ln in voucher.ledger_lines:
                ledger_rule = self._lookup("Ledger", ln.ledger_name)
                acct_name = ledger_rule.erp_name if ledger_rule else ln.ledger_name
                amt = abs(ln.amount)
                accounts.append(
                    {
                        "account": acct_name,
                        "debit_in_account_currency": amt if ln.is_deemed_positive else 0.0,
                        "credit_in_account_currency": 0.0 if ln.is_deemed_positive else amt,
                    }
                )
            payload = {
                "doctype": "Journal Entry",
                "company": self.default_company or voucher.company,
                "voucher_type": "Contra Entry" if voucher.voucher_type.strip().lower() == "contra" else "Journal Entry",
                "posting_date": voucher.date,
                "cheque_no": voucher.reference or voucher.voucher_number,
                "cheque_date": voucher.date,
                "user_remark": voucher.narration or f"Tally #{voucher.voucher_number}",
                "accounts": accounts,
                **sync_meta,
            }

        payload.update(self.resolve_udf_fields(voucher.raw_udfs))
        return doctype, payload
