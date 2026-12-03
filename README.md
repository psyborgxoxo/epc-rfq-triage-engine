# EPC RFQ Triage & HITL Margin Engine (LangGraph)

A **LangGraph Human-in-the-Loop (HITL)** commercial triage engine for EPC RFQs (SAP Ariba / Al Jubail). Deterministic BOQ pricing calculates gross margin and deal value, automatically pausing execution via `interrupt()` whenever margin drops below 18% or bid value exceeds 500,000 SAR.

## Architecture
- **Deterministic Pricing (`src/pricing.py`):** Offloads BOQ totals, gross margin %, and escalation triggers to pure Python.
- **Stateful Graph (`src/graph.py`):** Uses LangGraph `StateGraph`, `MemorySaver` checkpointer, and `interrupt()` / `Command(resume=...)` for commercial manager overrides.
- **Executive Brief (`src/agent.py`):** Generates a concise bid/no-bid commercial brief via Groq (`openai/gpt-oss-120b`) after approval.

## Quick Start
```bash
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env   # Add your GROQ_API_KEY

# Run deterministic unit & HITL graph tests (zero LLM calls)
python -m pytest -v

# Run interactive HITL triage demo
python -m src.agent