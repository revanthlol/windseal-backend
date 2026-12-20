"""Unit tests for the isolated Tally XML parser, mapper, and reconciliation engine."""

from __future__ import annotations

from windseal_core.adapters.tally.mapper import MappingRule, TallyMapper
from windseal_core.adapters.tally.reconcile import compute_guid_deletions, reconcile_snapshots
from windseal_core.adapters.tally.xml_parser import parse_tally_xml, sanitize_tally_xml

SAMPLE_XML = """<ENVELOPE>
  <BODY>
    <DESC>
      <STATICVARIABLES>
        <SVCURRENTCOMPANY>Windseal Test Pvt Ltd</SVCURRENTCOMPANY>
      </STATICVARIABLES>
    </DESC>
    <DATA>
      <TALLYMESSAGE>
        <LEDGER NAME="Acme Traders">
          <GUID>guid-led-001</GUID>
          <ALTERID>101</ALTERID>
          <PARENT>Sundry Debtors</PARENT>
          <PARTYGSTIN>27AABCU9603R1ZM</PARTYGSTIN>
          <EMAIL>billing@acme.example</EMAIL>
          <OPENINGBALANCE>-5000.00</OPENINGBALANCE>
          <UDF:SEGMENT>Industrial</UDF:SEGMENT>
        </LEDGER>
      </TALLYMESSAGE>
      <TALLYMESSAGE>
        <STOCKITEM NAME="Weather Seal Gasket">
          <GUID>guid-itm-001</GUID>
          <ALTERID>102</ALTERID>
          <PARENT>&#4; Primary</PARENT>
          <BASEUNITS>Nos</BASEUNITS>
          <HSNCODE>401693</HSNCODE>
          <OPENINGBALANCE>50 Nos</OPENINGBALANCE>
          <OPENINGRATE>120.50/Nos</OPENINGRATE>
        </STOCKITEM>
      </TALLYMESSAGE>
      <TALLYMESSAGE>
        <VOUCHER VCHTYPE="Sales">
          <GUID>guid-vch-001</GUID>
          <ALTERID>105</ALTERID>
          <VOUCHERTYPENAME>Sales</VOUCHERTYPENAME>
          <VOUCHERNUMBER>WS/26-27/001</VOUCHERNUMBER>
          <DATE>20261215</DATE>
          <PARTYLEDGERNAME>Acme Traders</PARTYLEDGERNAME>
          <NARRATION>Dispatch batch 1</NARRATION>
          <ALLLEDGERENTRIES.LIST>
            <LEDGERNAME>Acme Traders</LEDGERNAME>
            <ISDEEMEDPOSITIVE>Yes</ISDEEMEDPOSITIVE>
            <AMOUNT>-1180.00</AMOUNT>
          </ALLLEDGERENTRIES.LIST>
          <ALLLEDGERENTRIES.LIST>
            <LEDGERNAME>Sales Account</LEDGERNAME>
            <ISDEEMEDPOSITIVE>No</ISDEEMEDPOSITIVE>
            <AMOUNT>1180.00</AMOUNT>
          </ALLLEDGERENTRIES.LIST>
          <ALLINVENTORYENTRIES.LIST>
            <STOCKITEMNAME>Weather Seal Gasket</STOCKITEMNAME>
            <BILLEDQTY>10 Nos</BILLEDQTY>
            <RATE>100.00/Nos</RATE>
            <AMOUNT>1000.00</AMOUNT>
          </ALLINVENTORYENTRIES.LIST>
        </VOUCHER>
      </TALLYMESSAGE>
    </DATA>
  </BODY>
</ENVELOPE>
"""


def test_sanitize_strips_tally_control_chars():
    assert "&#4;" not in sanitize_tally_xml("&#4; Primary")
    assert "\x04" not in sanitize_tally_xml("\x04 Primary")


def test_parse_tally_xml_extracts_masters_and_vouchers():
    env = parse_tally_xml(SAMPLE_XML)
    assert env.company == "Windseal Test Pvt Ltd"
    assert env.max_alter_id == 105
    assert len(env.ledgers) == 1
    assert len(env.stock_items) == 1
    assert len(env.vouchers) == 1

    ledger = env.ledgers[0]
    assert ledger.guid == "guid-led-001"
    assert ledger.gstin == "27AABCU9603R1ZM"
    assert ledger.raw_udfs == {"UDF:SEGMENT": "Industrial"}

    item = env.stock_items[0]
    assert item.opening_balance == 50.0
    assert item.opening_rate == 120.5
    assert item.hsn_code == "401693"

    vch = env.vouchers[0]
    assert vch.date == "2026-12-15"
    assert vch.total_amount == 1180.0
    assert vch.inventory_lines[0].billed_qty == 10.0
    assert vch.inventory_lines[0].uom == "Nos"


def test_mapper_defaults_and_db_overrides():
    env = parse_tally_xml(SAMPLE_XML)
    mapper = TallyMapper(
        rules=[
            MappingRule(
                mapping_type="UDF Field",
                tally_name="UDF:SEGMENT",
                erp_doctype="Customer",
                erp_name="market_segment",
            ),
            MappingRule(
                mapping_type="Stock Group",
                tally_name="Primary",
                erp_doctype="Item Group",
                erp_name="Products",
            ),
        ],
        default_company="Windseal Test Pvt Ltd",
    )

    dt, cust = mapper.map_ledger_to_party(env.ledgers[0])
    assert dt == "Customer"
    assert cust["customer_name"] == "Acme Traders"
    assert cust["market_segment"] == "Industrial"
    assert cust["tally_guid"] == "guid-led-001"

    item = mapper.map_stock_item(env.stock_items[0])
    assert item["item_group"] == "Products"
    assert item["stock_uom"] == "Nos"

    vdt, inv = mapper.map_voucher(env.vouchers[0])
    assert vdt == "Sales Invoice"
    assert inv["customer"] == "Acme Traders"
    assert inv["tally_total_amount"] == 1180.0
    assert inv["items"][0]["qty"] == 10.0
    assert inv["items"][0]["rate"] == 100.0


def test_reconcile_snapshots_and_guid_deletions():
    tally_rows = [
        {"category": "Trial Balance", "reference_key": "Sales", "amount": 1000.0},
        {"category": "Receivables", "reference_key": "Acme", "amount": 500.0},
        {"category": "Stock", "reference_key": "Gasket", "amount": 20.0},
    ]
    erp_rows = [
        {"category": "Trial Balance", "reference_key": "Sales", "amount": 1000.5},
        {"category": "Receivables", "reference_key": "Acme", "amount": 525.0},
        {"category": "Payables", "reference_key": "VendorA", "amount": 100.0},
    ]
    report = reconcile_snapshots(tally_rows, erp_rows, tolerance=1.0)
    assert report["overall_status"] == "Drift Detected"
    assert report["drift_line_count"] == 3
    by_key = {(ln["category"], ln["reference_key"]): ln for ln in report["lines"]}
    assert by_key[("Trial Balance", "Sales")]["status"] == "Matched"
    assert by_key[("Receivables", "Acme")]["status"] == "Drift"
    assert by_key[("Stock", "Gasket")]["status"] == "Missing in ERP"
    assert by_key[("Payables", "VendorA")]["status"] == "Missing in Tally"

    deleted = compute_guid_deletions(["g1", "g2", "g3"], ["g1", "g3", "g4"])
    assert deleted == ["g2"]
