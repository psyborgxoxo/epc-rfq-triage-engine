# EPC RFQ Triage Engine

![Python](https://img.shields.io/badge/Python-3.11+-blue.svg)
![Pytest](https://img.shields.io/badge/Tests-5%20Passing-brightgreen.svg)
![Framework](https://img.shields.io/badge/LangGraph-Stateful%20HITL-orange.svg)

A **stateful, LangGraph-powered commercial RFQ triage and margin guardrail engine** built for **Lusail Vertex Company** (Al Jubail, KSA — Saudi Aramco Registered Vendor `10121275`, ISO 9001/14001/45001).

It ingests client **Bill of Quantities (BOQ)** spreadsheets (`.xlsx` or `.csv`), calculates deterministic bid pricing and gross margins in Python, pauses mid-execution via LangGraph `interrupt()` when commercial risk thresholds are breached, and exports grounded executive briefs locally for management sign-off.

---

## Business Purpose

In Saudi Arabia's EPC sector, winning a bid at the wrong margin can wipe out quarterly profitability. This engine acts as **Stage 2** of the commercial funnel (directly following `epc-b2b-outreach-crew`):

1. **Ingests** messy Excel (`.xlsx`) or CSV BOQ sheets from Tier-1 EPCs (e.g., Samsung E&A, Nesma & Partners, SABIC).
2. **Prices** every line item deterministically in Python—never delegating arithmetic to an LLM.
3. **Enforces** commercial risk guardrails:
   * **Minimum Gross Margin:** `< 18.0%` triggers mandatory escalation.
   * **Executive Review Cap:** Total bid `>= 500,000 SAR` triggers mandatory escalation.
4. **Pauses & Resumes** execution via LangGraph `MemorySaver` and `interrupt()`, allowing a commercial manager to approve with an override note or reject the bid.
5. **Exports** a grounded executive commercial brief and structured pricing summary locally (`triage_output.json` and `triage_brief.md`).

---

## Stateful LangGraph Workflow

1. **BOQ Ingestion & Validation (`src/loader.py`, `src/schemas.py`):** Auto-maps common BOQ column aliases (`Item Code`, `Qty`, `Unit Cost`, `Unit Price`, etc.) from `.xlsx` or `.csv` files into validated Pydantic models (`RFQPayload`, `BOQLineItem`).
2. **Deterministic Pricing (`src/pricing.py`):** Computes exact `total_cost_sar`, `total_bid_sar`, and `gross_margin_pct` with zero LLM involvement.
3. **Commercial Risk Gate (`src/graph.py`):** Routes routine, healthy-margin bids straight to auto-approval, and routes high-value or low-margin bids to the HITL gate.
4. **HITL Pause & Override (`interrupt()` + `MemorySaver`):** Freezes graph state under a `thread_id`, surfaces exact escalation reasons, and resumes cleanly via `Command(resume=...)` once a manager enters a decision and override note.
5. **Grounded Executive Brief & Local Export (`src/agent.py`):** Calls Groq (`temperature=0.0`) with strict anti-hallucination constraints to summarize only verified figures, then writes local `triage_output.json` and `triage_brief.md` artifacts.

---

## Key Engineering Highlights

* **Zero-LLM Arithmetic:** All BOQ totals and profit margins are calculated deterministically in Python (`src/pricing.py`).
* **True Pause-and-Resume HITL:** Uses LangGraph's native `interrupt()` and `Command(resume=...)` with `MemorySaver` checkpointing—not simple `if/else` terminal prompts.
* **Excel & CSV BOQ Auto-Mapper:** Reads `.xlsx` workbooks via `openpyxl` (`data_only=True`, `read_only=True`) and `.csv` files via Python's standard library, normalizing varied client headers automatically.
* **Anti-Hallucination Brief Generation:** System prompts restrict Groq strictly to the deterministic figures, escalation reasons, and override notes in state—preventing invented baselines or fabricated pipeline stats.
* **Zero-Cost Offline CI:** All 5 `pytest` unit tests run offline with zero API keys, verifying auto-approval, HITL override approval, high-value rejection, CSV/Excel BOQ loading, and local artifact exports.
* **Client Pricing Privacy:** `.gitignore` excludes client `.xlsx` sheets, `triage_output.json`, `triage_brief.md`, and `.env` by default.

---

## Project Structure

```text
epc-rfq-triage-engine/
├── src/
│   ├── agent.py          # CLI (--boq), HITL resume handler, grounded Groq brief & local export
│   ├── config.py         # Margin/value thresholds (18%, 500k SAR) & Groq settings
│   ├── graph.py          # LangGraph StateGraph, conditional routing, interrupt() & MemorySaver
│   ├── loader