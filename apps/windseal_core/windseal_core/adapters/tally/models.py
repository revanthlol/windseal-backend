"""Typed domain models representing standard Tally Prime / ERP 9 records."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class TallyLedger:
    guid: str
    alter_id: int
    name: str
    parent_group: str = ""
    company: str = ""
    gstin: str = ""
    state: str = ""
    opening_balance: float = 0.0
    email: str = ""
    phone: str = ""
    address: str = ""
    raw_udfs: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class TallyStockItem:
    guid: str
    alter_id: int
    name: str
    parent_group: str = ""
    company: str = ""
    base_unit: str = "Nos"
    hsn_code: str = ""
    opening_balance: float = 0.0
    opening_rate: float = 0.0
    raw_udfs: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class TallyVoucherLine:
    ledger_name: str
    amount: float
    is_deemed_positive: bool = False
    stock_item_name: str = ""
    billed_qty: float = 0.0
    rate: float = 0.0
    uom: str = ""


@dataclass(frozen=True)
class TallyVoucher:
    guid: str
    alter_id: int
    voucher_type: str
    voucher_number: str
    date: str  # ISO YYYY-MM-DD
    company: str = ""
    party_ledger_name: str = ""
    total_amount: float = 0.0
    narration: str = ""
    reference: str = ""
    is_cancelled: bool = False
    ledger_lines: tuple[TallyVoucherLine, ...] = ()
    inventory_lines: tuple[TallyVoucherLine, ...] = ()
    raw_udfs: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class TallyEnvelope:
    company: str = ""
    max_alter_id: int = 0
    ledgers: tuple[TallyLedger, ...] = ()
    stock_items: tuple[TallyStockItem, ...] = ()
    vouchers: tuple[TallyVoucher, ...] = ()
