from __future__ import annotations

import csv
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Font
from src.config_loader import ProductionConfig, load_production_config

DEFAULT_EXPORT_COLUMNS = [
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


def build_quotation_rows(
    rfq_data: dict,
    config: ProductionConfig | None = None,
) -> tuple[list[dict], dict]:
    """Compute sell-side quotation line items and 15% KSA VAT totals."""
    cfg = config or load_production_config()
    boq_cfg = cfg.boq_and_quotation
    vat_rate = boq_cfg.vat_rate_pct / 100.0
    vat_mode = boq_cfg.vat_mode

    rows: list[dict] = []
    subtotal_excl = 0.0
    total_vat = 0.0
    grand_total_incl = 0.0

    for idx, item in enumerate(rfq_data.get("line_items", []), start=1):
        qty = float(item["quantity"])
        unit_sell = round(float(item["unit_bid_sar"]), 2)

        if vat_mode == "inclusive":
            line_incl = round(qty * unit_sell, 2)
            line_excl = round(line_incl / (1.0 + vat_rate), 2)
            line_vat = round(line_incl - line_excl, 2)
        else:
            line_excl = round(qty * unit_sell, 2)
            line_vat = round(line_excl * vat_rate, 2)
            line_incl = round(line_excl + line_vat, 2)

        subtotal_excl += line_excl
        total_vat += line_vat
        grand_total_incl += line_incl

        rows.append(
            {
                "Line_No": idx,
                "Item_Code": str(item["item_code"]).strip(),
                "Description": str(item.get("description", "")).strip(),
                "UOM": str(item.get("uom") or "Unit").strip(),
                "Qty": int(qty) if qty.is_integer() else round(qty, 4),
                "Unit_Sell_SAR": unit_sell,
                "Line_Total_Excl_VAT_SAR": line_excl,
                "VAT_15_Pct_SAR": line_vat,
                "Line_Total_Incl_VAT_SAR": line_incl,
            }
        )

    summary = {
        "rfq_id": rfq_data.get("rfq_id", ""),
        "client": rfq_data.get("client", ""),
        "currency": boq_cfg.currency,
        "vat_rate_pct": boq_cfg.vat_rate_pct,
        "vat_mode": vat_mode,
        "subtotal_excl_vat_sar": round(subtotal_excl, 2),
        "total_vat_sar": round(total_vat, 2),
        "grand_total_incl_vat_sar": round(grand_total_incl, 2),
    }
    return rows, summary


def export_quotation_files(
    final_state: dict,
    output_dir: str | Path = ".",
    config: ProductionConfig | None = None,
) -> tuple[Path, Path]:
    """Export quotation_import.csv and quotation_import.xlsx without internal cost data."""
    cfg = config or load_production_config()
    columns = cfg.boq_and_quotation.quotation_software_export_columns or DEFAULT_EXPORT_COLUMNS
    rows, summary = build_quotation_rows(final_state["rfq"], config=cfg)

    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    csv_path = out / "quotation_import.csv"
    xlsx_path = out / "quotation_import.xlsx"

    # Write UTF-8 with BOM so Windows Excel opens CSV directly without encoding issues
    with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)

    wb = Workbook()
    ws = wb.active
    ws.title = "Quotation_Import"
    ws.append(columns)
    for cell in ws[1]:
        cell.font = Font(bold=True)

    for row in rows:
        ws.append([row.get(col, "") for col in columns])

    # Append grand-total summary footer row
    total_row_map = {
        "Line_No": "",
        "Item_Code": "GRAND_TOTAL",
        "Description": f"Total Quotation ({summary['currency']} | VAT {summary['vat_rate_pct']}% {summary['vat_mode']})",
        "UOM": "",
        "Qty": "",
        "Unit_Sell_SAR": "",
        "Line_Total_Excl_VAT_SAR": summary["subtotal_excl_vat_sar"],
        "VAT_15_Pct_SAR": summary["total_vat_sar"],
        "Line_Total_Incl_VAT_SAR": summary["grand_total_incl_vat_sar"],
    }
    ws.append([total_row_map.get(col, "") for col in columns])
    for cell in ws[ws.max_row]:
        cell.font = Font(bold=True)

    wb.save(xlsx_path)
    wb.close()
    return csv_path, xlsx_path
