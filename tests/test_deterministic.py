from langgraph.types import Command
from src.graph import build_rfq_graph
from src.pricing import compute_boq_metrics
from src.schemas import BOQLineItem, RFQPayload
from openpyxl import Workbook
from src.agent import export_triage_artifacts
from src.loader import load_rfq_from_boq


def test_auto_approve_healthy_margin(tmp_path):
    rfq = RFQPayload(
        rfq_id="RFQ-AUTO-01",
        client="Ma'aden",
        project_name="Scaffolding Supply",
        line_items=[
            BOQLineItem(item_code="SCF-1", description="Scaffolding", quantity=10, unit_cost_sar=1000, unit_bid_sar=1500)
        ],
    )
    metrics = compute_boq_metrics(rfq)
    assert metrics["gross_margin_pct"] == 33.33
    assert metrics["requires_hitl"] is False

    graph = build_rfq_graph(db_path=tmp_path / "test_auto_01.db")
    config = {"configurable": {"thread_id": "test-auto-01"}}
    result = graph.invoke({"rfq": rfq.model_dump()}, config=config)
    assert result["final_status"] == "AUTO_APPROVED"


def test_hitl_pause_and_approve_override(tmp_path):
    rfq = RFQPayload(
        rfq_id="RFQ-LOW-MARGIN",
        client="SABIC",
        project_name="Crane Support",
        line_items=[
            BOQLineItem(item_code="CRN-1", description="100T Crane", quantity=10, unit_cost_sar=9000, unit_bid_sar=10000)
        ],
    )
    graph = build_rfq_graph(db_path=tmp_path / "test_hitl_approve.db")
    config = {"configurable": {"thread_id": "test-hitl-approve"}}

    graph.invoke({"rfq": rfq.model_dump()}, config=config)
    snapshot = graph.get_state(config)
    assert snapshot.next == ("hitl_review",)

    resumed = graph.invoke(
        Command(resume={"decision": "approved", "notes": "GM approved for key account"}),
        config=config,
    )
    assert resumed["final_status"] == "APPROVED_WITH_OVERRIDE"
    assert resumed["override_notes"] == "GM approved for key account"


def test_hitl_high_value_rejection(tmp_path):
    rfq = RFQPayload(
        rfq_id="RFQ-HIGH-VAL",
        client="Saudi Aramco",
        project_name="Turnaround Package",
        line_items=[
            BOQLineItem(item_code="PKG-1", description="Turnaround Crew", quantity=100, unit_cost_sar=4000, unit_bid_sar=6000)
        ],
    )
    graph = build_rfq_graph(db_path=tmp_path / "test_hitl_reject.db")
    config = {"configurable": {"thread_id": "test-hitl-reject"}}

    graph.invoke({"rfq": rfq.model_dump()}, config=config)
    assert graph.get_state(config).next == ("hitl_review",)

    resumed = graph.invoke(
        Command(resume={"decision": "rejected", "notes": "Resource capacity unavailable"}),
        config=config,
    )
    assert resumed["final_status"] == "REJECTED_BY_COMMERCIAL"

def test_load_boq_from_csv_and_xlsx(tmp_path):
    csv_file = tmp_path / "sample_boq.csv"
    csv_file.write_text(
        "Item Code,Description,Qty,Unit Cost,Unit Price\n"
        "CRN-100T,100T Mobile Crane,10,8000,10500\n"
        "RIG-CREW,Certified Riggers,20,3000,4000\n",
        encoding="utf-8",
    )
    rfq_csv = load_rfq_from_boq(csv_file, rfq_id="RFQ-CSV-001")
    assert rfq_csv["rfq_id"] == "RFQ-CSV-001"
    assert len(rfq_csv["line_items"]) == 2
    assert rfq_csv["line_items"][0]["unit_bid_sar"] == 10500.0

    xlsx_file = tmp_path / "sample_boq.xlsx"
    wb = Workbook()
    ws = wb.active
    ws.append(["Code", "Scope", "Quantity", "Cost", "Bid"])
    ws.append(["CAB-MOD", "Portable Site Cabin", 4, 15000, 19500])
    wb.save(xlsx_file)

    rfq_xlsx = load_rfq_from_boq(xlsx_file, rfq_id="RFQ-XLSX-001")
    assert rfq_xlsx["rfq_id"] == "RFQ-XLSX-001"
    assert len(rfq_xlsx["line_items"]) == 1
    assert rfq_xlsx["line_items"][0]["item_code"] == "CAB-MOD"


def test_export_triage_artifacts(tmp_path):
    mock_state = {
        "rfq": {
            "rfq_id": "RFQ-TEST-99",
            "client": "Nesma & Partners",
            "project_name": "Jubail Support",
            "site_location": "Al Jubail Industrial City",
            "line_items": [{"item_code": "CRN-100T", "quantity": 5, "unit_cost_sar": 8000, "unit_bid_sar": 10000}],
        },
        "total_cost_sar": 40000.0,
        "total_bid_sar": 50000.0,
        "gross_margin_pct": 20.0,
        "final_status": "AUTO_APPROVED",
        "escalation_reasons": [],
        "override_notes": "",
    }
    json_path, md_path = export_triage_artifacts(mock_state, "Approved brief.", output_dir=tmp_path)
    assert json_path.exists()
    assert md_path.exists()
    assert "RFQ-TEST-99" in md_path.read_text(encoding="utf-8")


def test_sqlite_checkpoint_survives_restart(tmp_path):
    db_file = tmp_path / "test_checkpoints.db"
    config = {"configurable": {"thread_id": "RFQ-PERSIST-01"}}
    low_margin_rfq = {
        "rfq_id": "RFQ-PERSIST-01",
        "client": "Samsung E&A",
        "project_name": "Persistence Test",
        "site_location": "Al Jubail Industrial City",
        "line_items": [{"item_code": "CRN-100T","description": "100T Mobile Crane", "quantity": 10, "unit_cost_sar": 9000, "unit_bid_sar": 10000}],
    }

    # Session 1: Graph pauses at HITL gate and exits
    graph_session_1 = build_rfq_graph(db_path=db_file)
    graph_session_1.invoke({"rfq": low_margin_rfq}, config=config)
    assert graph_session_1.get_state(config).next

    # Session 2: Fresh graph instance loads state from disk and resumes
    graph_session_2 = build_rfq_graph(db_path=db_file)
    assert graph_session_2.get_state(config).next
    resumed = graph_session_2.invoke(
        Command(resume={"decision": "approved", "notes": "Approved after restart"}),
        config=config,
    )
    assert resumed["final_status"] == "APPROVED_WITH_OVERRIDE"
    assert resumed["override_notes"] == "Approved after restart"