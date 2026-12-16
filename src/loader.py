import csv
from pathlib import Path
from openpyxl import load_workbook
from src.schemas import BOQLineItem, RFQPayload

HEADER_ALIASES = {
    "item_code": ["item_code", "item code", "code", "item", "item_no", "item no", "boq_item"],
    "description": ["description", "desc", "item_description", "scope", "service"],
    "uom": ["uom", "unit", "unit_of_measure", "units_of_measure"],
    "quantity": ["quantity", "qty", "units", "count"],
    "unit_cost_sar": ["unit_cost_sar", "unit_cost", "unit cost", "cost_sar", "cost"],
    "unit_bid_sar": ["unit_bid_sar", "unit_bid", "unit bid", "unit_price_sar", "unit_price", "unit price", "bid", "price"],
}

SUMMARY_MARKERS = ("total", "sub-total", "subtotal", "grand total")


def _normalize_header(header: str) -> str:
    return str(header or "").strip().lower().replace("-", "_")


def _has_boq_headers(headers: list | tuple) -> bool:
    normalized = {_normalize_header(h) for h in headers if h is not None}
    has_code = any(alias in normalized for alias in HEADER_ALIASES["item_code"])
    has_qty = any(alias in normalized for alias in HEADER_ALIASES["quantity"])
    has_bid = any(alias in normalized for alias in HEADER_ALIASES["unit_bid_sar"])
    return has_code and has_qty and has_bid


def _parse_numeric(raw_val: object, field_label: str, context: str) -> float:
    if raw_val is None or str(raw_val).strip() == "":
        raise ValueError(f"{context}: missing required numeric value for '{field_label}'.")
    try:
        return float(str(raw_val).replace(",", "").strip())
    except ValueError as exc:
        raise ValueError(f"{context}: invalid numeric value '{raw_val}' for '{field_label}'.") from exc


def _map_row(raw_row: dict, context: str = "BOQ row") -> dict | None:
    normalized = {_normalize_header(k): v for k, v in raw_row.items() if k is not None}

    def pick(field: str, default=None):
        for alias in HEADER_ALIASES[field]:
            val = normalized.get(alias)
            if val is not None and str(val).strip() != "":
                return val
        return default

    item_code_raw = pick("item_code")
    desc_raw = pick("description", "")

    # Skip blank spacer rows or summary footer rows
    if item_code_raw is None or str(item_code_raw).strip() == "":
        return None
    item_code = str(item_code_raw).strip()
    if item_code.lower() in SUMMARY_MARKERS or str(desc_raw).strip().lower() in SUMMARY_MARKERS:
        return None

    quantity = _parse_numeric(pick("quantity"), "quantity", f"{context} [{item_code}]")
    unit_cost = _parse_numeric(pick("unit_cost_sar"), "unit_cost_sar", f"{context} [{item_code}]")
    unit_bid = _parse_numeric(pick("unit_bid_sar"), "unit_bid_sar", f"{context} [{item_code}]")

    if quantity <= 0:
        raise ValueError(f"{context} [{item_code}]: quantity must be greater than 0 (got {quantity}).")
    if unit_cost < 0:
        raise ValueError(f"{context} [{item_code}]: unit_cost_sar cannot be negative (got {unit_cost}).")
    if unit_bid < 0:
        raise ValueError(f"{context} [{item_code}]: unit_bid_sar cannot be negative (got {unit_bid}).")

    return {
        "item_code": item_code,
        "description": str(desc_raw).strip(),
        "uom": str(pick("uom", "Unit")).strip(),
        "quantity": quantity,
        "unit_cost_sar": unit_cost,
        "unit_bid_sar": unit_bid,
    }


def _read_csv_rows(path: Path) -> list[tuple[str, dict]]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        return [(f"{path.name} row {idx}", row) for idx, row in enumerate(reader, start=2)]


def _read_xlsx_rows(path: Path, multi_sheet: bool = True) -> list[tuple[str, dict]]:
    wb = load_workbook(filename=path, data_only=True, read_only=True)
    try:
        sheets = [ws for ws in wb.worksheets if ws.sheet_state == "visible"] if multi_sheet else [wb.active]
        raw_rows: list[tuple[str, dict]] = []

        for ws in sheets:
            rows_iter = ws.iter_rows(values_only=True)
            headers = next(rows_iter, None)
            if not headers or not _has_boq_headers(headers):
                continue

            for row_idx, values in enumerate(rows_iter, start=2):
                if not any(v is not None and str(v).strip() != "" for v in values):
                    continue
                row_dict = dict(zip(headers, values))
                raw_rows.append((f"Sheet '{ws.title}' row {row_idx}", row_dict))

        return raw_rows
    finally:
        wb.close()


def load_rfq_from_boq(
    file_path: str | Path,
    rfq_id: str | None = None,
    client: str = "Tier-1 EPC Client (KSA)",
    project_name: str = "EPC Industrial Support Package",
    site_location: str = "Al Jubail Industrial City",
    multi_sheet: bool = True,
) -> dict:
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"BOQ file not found: {path}")

    suffix = path.suffix.lower()
    if suffix == ".csv":
        contextual_rows = _read_csv_rows(path)
    elif suffix in {".xlsx", ".xlsm"}:
        contextual_rows = _read_xlsx_rows(path, multi_sheet=multi_sheet)
    else:
        raise ValueError(f"Unsupported BOQ format '{suffix}'. Use .xlsx or .csv.")

    line_items: list[BOQLineItem] = []
    for context, raw_row in contextual_rows:
        mapped = _map_row(raw_row, context=context)
        if mapped:
            line_items.append(BOQLineItem(**mapped))

    if not line_items:
        raise ValueError(f"No valid BOQ line items found in {path.name}.")

    payload = RFQPayload(
        rfq_id=rfq_id or f"RFQ-{path.stem.upper()}",
        client=client,
        project_name=project_name,
        site_location=site_location,
        line_items=line_items,
    )
    return payload.model_dump()
