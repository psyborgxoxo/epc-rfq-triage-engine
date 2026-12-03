from groq import Groq
from langgraph.types import Command
from src.config import GROQ_API_KEY, MODEL
from src.graph import build_rfq_graph

SAMPLE_RFQ = {
    "rfq_id": "ARIBA-RFQ-2026-0842",
    "client": "SABIC Yanbu / Al Jubail Industrial Services",
    "project_name": "Turnaround Mechanical & Crane Support Package",
    "site_location": "Al Jubail Industrial City",
    "line_items": [
        {
            "item_code": "CRN-100T",
            "description": "100T Mobile Crane + Certified Operator (30 days)",
            "quantity": 30,
            "unit_cost_sar": 8500.0,
            "unit_bid_sar": 9600.0,
        },
        {
            "item_code": "RIG-CREW",
            "description": "Aramco-Certified Rigging Crew (30 days)",
            "quantity": 30,
            "unit_cost_sar": 4200.0,
            "unit_bid_sar": 4900.0,
        },
    ],
}


def generate_executive_brief(final_state: dict) -> str:
    if not GROQ_API_KEY:
        raise ValueError("GROQ_API_KEY is missing. Add it to .env before running.")

    client = Groq(api_key=GROQ_API_KEY)
    prompt = (
        f"Write a concise 4-bullet executive commercial brief for RFQ {final_state['rfq']['rfq_id']} "
        f"({final_state['rfq']['project_name']}). "
        f"Total Cost: {final_state['total_cost_sar']:,.2f} SAR | "
        f"Total Bid: {final_state['total_bid_sar']:,.2f} SAR | "
        f"Gross Margin: {final_state['gross_margin_pct']}% | "
        f"Final Status: {final_state['final_status']} | "
        f"Override Notes: {final_state.get('override_notes', 'N/A')}."
    )
    resp = client.chat.completions.create(
        model=MODEL,
        temperature=0.0,
        messages=[
            {"role": "system", "content": "You are a Senior EPC Commercial Bid Manager in Al Jubail."},
            {"role": "user", "content": prompt},
        ],
    )
    return resp.choices[0].message.content or ""


def run_interactive_triage():
    graph = build_rfq_graph()
    config = {"configurable": {"thread_id": SAMPLE_RFQ["rfq_id"]}}

    print(f"[Triage] Evaluating {SAMPLE_RFQ['rfq_id']}...")
    state = graph.invoke({"rfq": SAMPLE_RFQ}, config=config)

    snapshot = graph.get_state(config)
    if snapshot.next:
        print("\n[HITL PAUSE] Commercial escalation triggered:")
        for reason in state.get("escalation_reasons", []):
            print(f"  - {reason}")
        choice = input("Enter decision (approved/rejected) [approved]: ").strip().lower() or "approved"
        notes = input("Override notes [Strategic client retention]: ").strip() or "Strategic client retention"
        state = graph.invoke(Command(resume={"decision": choice, "notes": notes}), config=config)

    print(f"\n[Final Status] {state['final_status']} (Margin: {state['gross_margin_pct']}%)")
    brief = generate_executive_brief(state)
    print("\n--- Executive Commercial Brief ---\n" + brief)


if __name__ == "__main__":
    run_interactive_triage()