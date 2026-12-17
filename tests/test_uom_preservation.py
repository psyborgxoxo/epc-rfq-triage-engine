import csv
from pathlib import Path
import openpyxl

from src.config_loader import load_production_config
from src.graph import build_rfq_graph
from src.loader import load_rfq_from_boq
from src.quotation_exporter import export_quotation_files


def test_uom_survives_loader_graph_and_csv_export(tmp_path: Path):
    boq_path = tmp_path / "uom_test.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "BOQ"
    ws.append(["Item Code", "Description", "UOM", "Qty", "Unit Cost", "Unit Bid"])
    ws.append(["CRN-100T", "100T Mobile Crane", "Day", 10, 8000, 10000])
    ws.append(["CAB-OFF", "Site Office Cabin", "Month", 2, 4000, 5000])
    ws.append(["LOWBED-MOB", "Mobilization", "Lot", 1, 6000, 7500])
    ws.append(["MISC-01", "Unlabeled Unit Item", "", 1, 1000, 1250])
    wb.save(boq_path)
    wb.close()

    prod_cfg = load_production_config("config/lusail_vertex_prod.json")
    rfq_data = load_rfq_from_boq(
        boq_path,
        rfq_id="TEST-UOM-001",
        client="SABIC Petrokemya",
        project_name="UOM Roundtrip Test",
        site_location="Al Jubail Industrial City",
        multi_sheet=prod_cfg.boq_and_quotation.multi_sheet_enabled,
    )
    rfq_data["tier"] = 1

    # Loader + Pydantic schema must retain explicit UOMs and default blanks to "Unit"
    assert [item["uom"] for item in rfq_data["line_items"]] == ["Day", "Month", "Lot", "Unit"]

    # Graph state (cost 95,000 / bid 118,750 -> 20.0% margin, auto-approved under Tier 1)
    graph = build_rfq_graph(db_path=tmp_path / "test_uom.db")
    state = graph.invoke({"rfq": rfq_data}, config={"configurable": {"thread_id": "TEST-UOM-001"}})
    csv_path, _ = export_quotation_files(state, output_dir=tmp_path / "out", config=prod_cfg)

    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))

    assert [r["UOM"] for r in rows] == ["Day", "Month", "Lot", "Unit"]
    assert [r["Item_Code"] for r in rows] == ["CRN-100T", "CAB-OFF", "LOWBED-MOB", "MISC-01"]
