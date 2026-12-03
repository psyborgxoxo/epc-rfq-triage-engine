from langgraph.types import Command
from src.graph import build_rfq_graph
from src.pricing import compute_boq_metrics
from src.schemas import BOQLineItem, RFQPayload


def test_auto_approve_healthy_margin():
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

    graph = build_rfq_graph()
    config = {"configurable": {"thread_id": "test-auto-01"}}
    result = graph.invoke({"rfq": rfq.model_dump()}, config=config)
    assert result["final_status"] == "AUTO_APPROVED"


def test_hitl_pause_and_approve_override():
    rfq = RFQPayload(
        rfq_id="RFQ-LOW-MARGIN",
        client="SABIC",
        project_name="Crane Support",
        line_items=[
            BOQLineItem(item_code="CRN-1", description="100T Crane", quantity=10, unit_cost_sar=9000, unit_bid_sar=10000)
        ],
    )
    graph = build_rfq_graph()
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


def test_hitl_high_value_rejection():
    rfq = RFQPayload(
        rfq_id="RFQ-HIGH-VAL",
        client="Saudi Aramco",
        project_name="Turnaround Package",
        line_items=[
            BOQLineItem(item_code="PKG-1", description="Turnaround Crew", quantity=100, unit_cost_sar=4000, unit_bid_sar=6000)
        ],
    )
    graph = build_rfq_graph()
    config = {"configurable": {"thread_id": "test-hitl-reject"}}

    graph.invoke({"rfq": rfq.model_dump()}, config=config)
    assert graph.get_state(config).next == ("hitl_review",)

    resumed = graph.invoke(
        Command(resume={"decision": "rejected", "notes": "Resource capacity unavailable"}),
        config=config,
    )
    assert resumed["final_status"] == "REJECTED_BY_COMMERCIAL"