import csv
import openpyxl
from src.config_loader import ProductionConfig
from src.quotation_exporter import build_quotation_rows, export_quotation_files


SAMPLE_STATE = {
    "rfq": {
        "rfq_id": "SABIC-Q-2026-01",
        "client": "SABIC",
        "line_items": [
            {
                "item_code": "CRN-100T",
                "description": "100T Mobile Crane",
                "uom": "Day",
                "quantity": 10,
                "unit_cost_sar": 8000.0,
                "unit_bid_sar": 10000.0,
            },
            {
                "item_code": "RIG-01",
                "description": "Rigging Crew",
                "uom": "Day",
                "quantity": 5,
                "unit_cost_sar": 3000.0,
                "unit_bid_sar": 4000.0,
            },
        ],
    }
}


def test_ksa_15_pct_vat_exclusive_calculations():
    rows, summary = build_quotation_rows(SAMPLE_STATE["rfq"])
    assert len(rows) == 2
    assert rows[0]["Line_Total_Excl_VAT_SAR"] == 100000.0
    assert rows[0]["VAT_15_Pct_SAR"] == 15000.0
    assert rows[0]["Line_Total_Incl_VAT_SAR"] == 115000.0
    assert summary["subtotal_excl_vat_sar"] == 120000.0
    assert summary["total_vat_sar"] == 18000.0
    assert summary["grand_total_incl_vat_sar"] == 138000.0


def test_ksa_15_pct_vat_inclusive_mode():
    cfg = ProductionConfig.model_validate(
        {"boq_and_quotation": {"vat_rate_pct": 15.0, "vat_mode": "inclusive"}}
    )
    rfq = {
        "rfq_id": "INCL-01",
        "line_items": [
            {
                "item_code": "SVC-01",
                "description": "Turnaround Support",
                "quantity": 1,
                "unit_cost_sar": 800.0,
                "unit_bid_sar": 1150.0,
            }
        ],
    }
    rows, summary = build_quotation_rows(rfq, config=cfg)
    assert rows[0]["Line_Total_Excl_VAT_SAR"] == 1000.0
    assert rows[0]["VAT_15_Pct_SAR"] == 150.0
    assert rows[0]["Line_Total_Incl_VAT_SAR"] == 1150.0
    assert summary["grand_total_incl_vat_sar"] == 1150.0


def test_export_quotation_csv_and_xlsx_strips_internal_costs(tmp_path):
    csv_path, xlsx_path = export_quotation_files(SAMPLE_STATE, output_dir=tmp_path)
    assert csv_path.exists()
    assert xlsx_path.exists()

    raw_csv = csv_path.read_text(encoding="utf-8-sig")
    assert "8000" not in raw_csv
    assert "unit_cost" not in raw_csv.lower()

    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        assert reader.fieldnames == [
            "Line_No",
            "Item_Code",
            "Description",
            "UOM",
            "Qty",
            "Unit_Sell_SAR",
            "Line_Total_Excl_VAT_SAR",
            "VAT_15_Pct_SAR",
            "Line_Total_Incl_VAT_SAR",
        ]
        parsed = list(reader)
        assert len(parsed) == 2
        assert parsed[1]["Line_Total_Incl_VAT_SAR"] == "23000.0"

    wb = openpyxl.load_workbook(xlsx_path, data_only=True)
    ws = wb["Quotation_Import"]
    assert ws.cell(row=4, column=2).value == "GRAND_TOTAL"
    assert ws.cell(row=4, column=9).value == 138000.0
    wb.close()
