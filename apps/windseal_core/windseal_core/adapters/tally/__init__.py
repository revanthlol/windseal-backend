"""Isolated Tally integration adapter.

Rule: nothing outside `windseal_core/adapters/tally/` imports Tally XML parsing
or assumes Tally field semantics.
"""

from windseal_core.adapters.tally.mapper import TallyMapper
from windseal_core.adapters.tally.models import (
    TallyLedger,
    TallyStockItem,
    TallyVoucher,
    TallyVoucherLine,
)
from windseal_core.adapters.tally.reconcile import compute_guid_deletions, reconcile_snapshots
from windseal_core.adapters.tally.xml_parser import parse_tally_xml

__all__ = [
    "TallyLedger",
    "TallyMapper",
    "TallyStockItem",
    "TallyVoucher",
    "TallyVoucherLine",
    "compute_guid_deletions",
    "parse_tally_xml",
    "reconcile_snapshots",
]
