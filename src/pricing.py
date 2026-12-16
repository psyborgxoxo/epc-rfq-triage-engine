from typing import Any
from src.config_loader import ProductionConfig, load_production_config
from src.schemas import RFQPayload


def compute_boq_metrics(
    rfq: RFQPayload,
    tier: int | None = None,
    config: ProductionConfig | None = None,
) -> dict[str, Any]:
    cfg = config or load_production_config()
    total_cost = sum(item.quantity * item.unit_cost_sar for item in rfq.line_items)
    total_bid = sum(item.quantity * item.unit_bid_sar for item in rfq.line_items)
    gross_margin_pct = round(((total_bid - total_cost) / total_bid) * 100, 2) if total_bid > 0 else 0.0

    requires_hitl, reasons = cfg.evaluate_guardrails(
        total_bid_sar=round(total_bid, 2),
        gross_margin_pct=gross_margin_pct,
        tier=tier,
    )

    return {
        "total_cost_sar": round(total_cost, 2),
        "total_bid_sar": round(total_bid, 2),
        "gross_margin_pct": gross_margin_pct,
        "requires_hitl": requires_hitl,
        "escalation_reasons": reasons,
    }
