import csv
from pathlib import Path
from openpyxl import load_workbook
from src.schemas import BOQLineItem, RFQPayload

HEADER_ALIASES = {
    "item_code": ["item_code", "item code", "code", "item", "item_no", "item no", "boq_item"],
    "description": ["description", "desc", "item_description", "scope", "service"],
    "quantity": ["quantity", "qty", "units", "count"],
    "unit_cost_sar": ["unit_cost_sar", "unit_cost", "unit cost", "cost_sar", "cost"],
    "unit_bid_sar": ["unit_bid_sar", "unit_bid", "unit bid", "unit_price_sar", "unit_price", "unit price", "bid", "price"],
}


def _normalize_header(header: str) -> str:
    return str(header or "").strip().lower().replace("-", "_")


def _map_row(raw_row: dict) -> dict | None:
    normalized = {_normalize_header(k): v for k, v in raw_row.items() if k is not None}

    def pick(field: str, default=None):
        for alias in HEADER_ALIASES[field]:
            val = normalized.get(alias)
            if val is not None and str(val).strip() != "":
                return val
        return default

    item_code = pick("item_code")
    qty = pick("quantity")
    cost = pick("unit_cost_sar")
    bid = pick("unit_bid_sar")

    if not item_code or qty is None or cost is None or bid is None:
        return None

    return {
        "item_code": str(item_code).strip(),
        "description": str(pick("description", "")).strip(),
        "quantity": float(str(qty).replace(",", "").strip()),
        "unit_cost_sar": float(str(cost).replace(",", "").strip()),
        "unit_bid_sar": float(str(bid).replace(",", "").strip()),
    }


def _read_csv_rows(path: Path) -> list[dict]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _read_xlsx_rows(path: Path) -> list[dict]:
    wb = load_workbook(filename=path, data_only=True, read_only=True)
    try:
        ws = wb.active
        rows_iter = ws.iter_rows(values_only=True)
        headers = next(rows_iter, None)
        if not headers:
            return []
        raw_rows: list[dict] = []
        for values in rows_iter:
            if not any(v is not None and str(v).strip() != "" for v in values):
                continue
            raw_rows.append(dict(zip(headers, values)))
        return raw_rows
    finally:
        wb.close()


def load_rfq_from_boq(
    file_path: str | Path,
    rfq_id: str | None = None,
    client: str = "Tier-1 EPC Client (KSA)",
    project_name: str = "EPC Industrial Support Package",
    site_location: str = "Al Jubail Industrial City",
) -> dict:
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"BOQ file not found: {path}")

    suffix = path.suffix.lower()
    if suffix == ".csv":
        raw_rows = _read_csv_rows(path)
    elif suffix in {".xlsx", ".xlsm"}:
        raw_rows = _read_xlsx_rows(path)
    else:
        raise ValueError(f"Unsupported BOQ format '{suffix}'. Use .xlsx or .csv.")

    line_items: list[BOQLineItem] = []
    for raw_row in raw_rows:
        mapped = _map_row(raw_row)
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