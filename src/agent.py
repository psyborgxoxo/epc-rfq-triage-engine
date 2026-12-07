import argparse
import json
from pathlib import Path
from groq import Groq
from langgraph.types import Command
from src.config import GROQ_API_KEY, MODEL
from src.graph import build_rfq_graph
from src.loader import load_rfq_from_boq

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
            {
                "role": "system",
                "content": (
                    "You are a Senior EPC Commercial Bid Manager in Al Jubail. "
                    "Use ONLY the exact figures, escalation reasons, and override notes provided. "
                    "Never invent baselines, pipeline values, schedule percentages, or unverified claims."
                ),
            },
            {"role": "user", "content": prompt},
        ],
    )
    return resp.choices[0].message.content or ""


def export_triage_artifacts(final_state: dict, brief: str, output_dir: str | Path = ".") -> tuple[Path, Path]:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    json_path = out / "triage_output.json"
    md_path = out / "triage_brief.md"

    payload = {
        "rfq_id": final_state["rfq"]["rfq_id"],
        "client": final_state["rfq"]["client"],
        "project_name": final_state["rfq"]["project_name"],
        "site_location": final_state["rfq"].get("site_location", "Al Jubail Industrial City"),
        "total_cost_sar": final_state["total_cost_sar"],
        "total_bid_sar": final_state["total_bid_sar"],
        "gross_margin_pct": final_state["gross_margin_pct"],
        "final_status": final_state["final_status"],
        "escalation_reasons": final_state.get("escalation_reasons", []),
        "override_notes": final_state.get("override_notes", ""),
        "line_items": final_state["rfq"]["line_items"],
        "executive_brief": brief,
    }
    json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    md_content = (
        f"# Commercial Triage Brief — {payload['rfq_id']}\n\n"
        f"- **Client:** {payload['client']}\n"
        f"- **Project:** {payload['project_name']}\n"
        f"- **Location:** {payload['site_location']}\n"
        f"- **Total Cost:** {payload['total_cost_sar']:,.2f} SAR\n"
        f"- **Total Bid:** {payload['total_bid_sar']:,.2f} SAR\n"
        f"- **Gross Margin:** {payload['gross_margin_pct']}%\n"
        f"- **Final Status:** {payload['final_status']}\n\n"
        f"## Executive Brief\n\n{brief}\n"
    )
    md_path.write_text(md_content, encoding="utf-8")
    return json_path, md_path


# def run_interactive_triage():
#     parser = argparse.ArgumentParser(description="EPC RFQ Triage & Margin Guardrail Engine")
#     parser.add_argument("--boq", type=str, help="Path to client BOQ file (.xlsx or .csv)")
#     parser.add_argument("--rfq-id", type=str, help="Optional RFQ identifier")
#     parser.add_argument("--client", type=str, default="Tier-1 EPC Client (KSA)", help="Client name")
#     parser.add_argument("--project", type=str, default="EPC Industrial Support Package", help="Project name")
#     parser.add_argument("--location", type=str, default="Al Jubail Industrial City", help="Site location")
#     args = parser.parse_args()

#     if args.boq:
#         rfq_data = load_rfq_from_boq(
#             args.boq,
#             rfq_id=args.rfq_id,
#             client=args.client,
#             project_name=args.project,
#             site_location=args.location,
#         )
#         print(f"[Input] Loaded {len(rfq_data['line_items'])} BOQ line items from {args.boq}")
#     else:
#         rfq_data = SAMPLE_RFQ

#     graph = build_rfq_graph()
#     config = {"configurable": {"thread_id": rfq_data["rfq_id"]}}

#     print(f"[Triage] Evaluating {rfq_data['rfq_id']}...")
#     state = graph.invoke({"rfq": rfq_data}, config=config)

#     snapshot = graph.get_state(config)
#     if snapshot.next:
#         print("\n[HITL PAUSE] Commercial escalation triggered:")
#         for reason in state.get("escalation_reasons", []):
#             print(f"  - {reason}")
#         choice = input("Enter decision (approved/rejected) [approved]: ").strip().lower() or "approved"
#         notes = input("Override notes [Strategic client retention]: ").strip() or "Strategic client retention"
#         state = graph.invoke(Command(resume={"decision": choice, "notes": notes}), config=config)

#     print(f"\n[Final Status] {state['final_status']} (Margin: {state['gross_margin_pct']}%)")
#     brief = generate_executive_brief(state)
#     print("\n--- Executive Commercial Brief ---\n" + brief)

#     json_path, md_path = export_triage_artifacts(state, brief)
#     print(f"\n[Export] Saved local triage artifacts -> {json_path.resolve()} & {md_path.resolve()}")


def run_interactive_triage():
    parser = argparse.ArgumentParser(description="EPC RFQ Triage & Margin Guardrail Engine")
    parser.add_argument("--boq", type=str, help="Path to client BOQ file (.xlsx or .csv)")
    parser.add_argument("--rfq-id", type=str, help="Optional RFQ identifier")
    parser.add_argument("--client", type=str, default="Tier-1 EPC Client (KSA)", help="Client name")
    parser.add_argument("--project", type=str, default="EPC Industrial Support Package", help="Project name")
    parser.add_argument("--location", type=str, default="Al Jubail Industrial City", help="Site location")
    parser.add_argument("--resume", type=str, help="Resume a previously paused RFQ by its rfq_id")
    parser.add_argument("--db", type=str, default="rfq_checkpoints.db", help="Path to SQLite checkpoint DB")
    args = parser.parse_args()

    graph = build_rfq_graph(db_path=args.db)

    if args.resume:
        config = {"configurable": {"thread_id": args.resume}}
        snapshot = graph.get_state(config)
        if not snapshot.values:
            raise ValueError(f"No saved checkpoint found for thread_id '{args.resume}' in {args.db}.")
        state = snapshot.values
        print(f"[Resume] Loaded paused checkpoint for {args.resume} from {args.db}")
    else:
        if args.boq:
            rfq_data = load_rfq_from_boq(
                args.boq,
                rfq_id=args.rfq_id,
                client=args.client,
                project_name=args.project,
                site_location=args.location,
            )
            print(f"[Input] Loaded {len(rfq_data['line_items'])} BOQ line items from {args.boq}")
        else:
            rfq_data = SAMPLE_RFQ

        config = {"configurable": {"thread_id": rfq_data["rfq_id"]}}
        print(f"[Triage] Evaluating {rfq_data['rfq_id']}...")
        state = graph.invoke({"rfq": rfq_data}, config=config)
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

    json_path, md_path = export_triage_artifacts(state, brief)
    print(f"\n[Export] Saved local triage artifacts -> {json_path.resolve()} & {md_path.resolve()}")

if __name__ == "__main__":
    run_interactive_triage()