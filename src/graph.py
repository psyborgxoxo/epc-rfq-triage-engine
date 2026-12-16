import sqlite3
from pathlib import Path
from typing import Literal
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt
from src.pricing import compute_boq_metrics
from src.schemas import RFQPayload, RFQState


def price_and_triage_node(state: RFQState) -> dict:
    rfq = RFQPayload(**state["rfq"])
    tier = state["rfq"].get("tier")
    metrics = compute_boq_metrics(rfq, tier=tier)
    return metrics


def route_after_triage(state: RFQState) -> Literal["hitl_review", "finalize"]:
    return "hitl_review" if state.get("requires_hitl") else "finalize"


def hitl_review_node(state: RFQState) -> dict:
    decision_payload = interrupt({
        "rfq_id": state["rfq"]["rfq_id"],
        "total_bid_sar": state["total_bid_sar"],
        "gross_margin_pct": state["gross_margin_pct"],
        "escalation_reasons": state["escalation_reasons"],
        "prompt": "Approve or reject this RFQ override?",
    })
    return {
        "human_decision": decision_payload.get("decision", "rejected"),
        "override_notes": decision_payload.get("notes", ""),
    }


def finalize_node(state: RFQState) -> dict:
    if not state.get("requires_hitl"):
        return {"final_status": "AUTO_APPROVED"}
    decision = state.get("human_decision", "rejected")
    status = "APPROVED_WITH_OVERRIDE" if decision == "approved" else "REJECTED_BY_COMMERCIAL"
    return {"final_status": status}


def build_rfq_graph(db_path: str | Path = "rfq_checkpoints.db"):
    builder = StateGraph(RFQState)
    builder.add_node("price_and_triage", price_and_triage_node)
    builder.add_node("hitl_review", hitl_review_node)
    builder.add_node("finalize", finalize_node)

    builder.add_edge(START, "price_and_triage")
    builder.add_conditional_edges(
        "price_and_triage",
        route_after_triage,
        {"hitl_review": "hitl_review", "finalize": "finalize"},
    )
    builder.add_edge("hitl_review", "finalize")
    builder.add_edge("finalize", END)

    conn = sqlite3.connect(str(db_path), check_same_thread=False)
    checkpointer = SqliteSaver(conn)
    checkpointer.setup()
    return builder.compile(checkpointer=checkpointer)
