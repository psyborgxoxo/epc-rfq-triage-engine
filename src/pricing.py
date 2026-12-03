from typing import Any
from src.config import HIGH_VALUE_THRESHOLD_SAR, MIN_AUTO_APPROVE_MARGIN_PCT
from src.schemas import RFQPayload


def compute_boq_metrics(rfq: RFQPayload) -> dict[str, Any]:
    total_cost = sum(item.quantity * item.unit_cost_sar for item in rfq.line_items)
    total_bid = sum(item.quantity * item.unit_bid_sar for item in rfq.line_items)
    gross_margin_pct = round(((total_bid - total_cost) / total_bid) * 100, 2) if total_bid > 0 else 0.0

    reasons: list[str] = []
    if gross_margin_pct < MIN_AUTO_APPROVE_MARGIN_PCT:
        reasons.append(
            f"Gross margin {gross_margin_pct}% is below {MIN_AUTO_APPROVE_MARGIN_PCT}% threshold."
        )
    if total_bid >= HIGH_VALUE_THRESHOLD_SAR:
        reasons.append(
            f"Total bid {total_bid:,.2f} SAR meets/exceeds {HIGH_VALUE_THRESHOLD_SAR:,.2f} SAR executive review limit."
        )

    return {
        "total_cost_sar": round(total_cost, 2),
        "total_bid_sar": round(total_bid, 2),
        "gross_margin_pct": gross_margin_pct,
        "requires_hitl": len(reasons) > 0,
        "escalation_reasons": reasons,
    }