import openpyxl
import pytest
from src.graph import build_rfq_graph
from src.loader import load_rfq_from_boq


def test_tier_2_margin_floor_escalates_19_pct_bid(tmp_path):
    graph = build_rfq_graph(db_path=tmp_path / "tier_test.db")
    rfq_payload = {
        "rfq_id": "TIER2-CHECK-01",
        "client": "Jubail Turnaround Contractor",
        "project_name": "Mechanical Support",
        "site_location": "Al Jubail",
        "tier": 2,
        "line_items": [
            {
                "item_code": "MECH-01",
                "description": "Pipefitter Crew",
                "quantity": 10,
                "unit_cost_sar": 8100.0,
                "unit_bid_sar": 10000.0,  # 19.0% margin: passes Tier 1 (18%), escalates Tier 2 (20%)
            }
        ],
    }
    config = {"configurable": {"thread_id": "TIER2-CHECK-01"}}
    state = graph.invoke({"rfq": rfq_payload}, config=config)
    snapshot = graph.get_state(config)
    assert snapshot.next == ("hitl_review",)
    assert any("Tier 2 threshold of 20.0%" in r for r in state["escalation_reasons"])


def test_multi_tab_xlsx_aggregates_boq_sheets_and_skips_cover_and_totals(tmp_path):
    boq_path = tmp_path / "sabic_multitab.xlsx"
    wb = openpyxl.Workbook()

    # Tab 1: Cover sheet (no BOQ columns -> skipped cleanly)
    ws_cover = wb.active
    ws_cover.title = "Cover_Notes"
    ws_cover.append(["SABIC Turnaround RFQ Instructions"])
    ws_cover.append(["Submit via SAP Ariba SLP"])

    # Tab 2: Cranes
    ws_cranes = wb.create_sheet("Cranes")
    ws_cranes.append(["Item Code", "Description", "Qty", "Unit Cost", "Unit Bid"])
    ws_cranes.append(["CRN-100T", "100T Mobile Crane", 5, 10000, 13000])
    ws_cranes.append(["TOTAL", "Subtotal Cranes", "", "", 65000])

    # Tab 3: Rigging
    ws_rigging = wb.create_sheet("Rigging")
    ws_rigging.append(["Item Code", "Description", "Qty", "Unit Cost", "Unit Bid"])
    ws_rigging.append(["RIG-01", "Certified Rigging Crew", 10, 4000, 5200])

    wb.save(boq_path)

    loaded = load_rfq_from_boq(boq_path, rfq_id="SABIC-MULTI-01", client="SABIC")
    assert len(loaded["line_items"]) == 2
    assert [item["item_code"] for item in loaded["line_items"]] == ["CRN-100T", "RIG-01"]


def test_rejects_negative_quantity_in_boq(tmp_path):
    boq_path = tmp_path / "bad_qty.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Equipment"
    ws.append(["Item Code", "Description", "Qty", "Unit Cost", "Unit Bid"])
    ws.append(["CRN-50T", "50T Crane", -2, 8000, 10000])
    wb.save(boq_path)

    with pytest.raises(ValueError, match="quantity must be greater than 0"):
        load_rfq_from_boq(boq_path)


def test_rejects_missing_unit_cost_in_boq(tmp_path):
    boq_path = tmp_path / "missing_cost.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Manpower"
    ws.append(["Item Code", "Description", "Qty", "Unit Cost", "Unit Bid"])
    ws.append(["SUP-01", "HSE Officer", 15, None, 1200])
    wb.save(boq_path)

    with pytest.raises(ValueError, match="missing required numeric value for 'unit_cost_sar'"):
        load_rfq_from_boq(boq_path)
