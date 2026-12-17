from typing import Literal, TypedDict
from pydantic import BaseModel, Field


class BOQLineItem(BaseModel):
    item_code: str
    description: str
    uom: str = "Unit"
    quantity: float = Field(gt=0)
    unit_cost_sar: float = Field(gt=0)
    unit_bid_sar: float = Field(gt=0)


class RFQPayload(BaseModel):
    rfq_id: str
    client: str
    project_name: str
    site_location: str = "Al Jubail Industrial City"
    line_items: list[BOQLineItem]


class RFQState(TypedDict, total=False):
    rfq: dict
    total_cost_sar: float
    total_bid_sar: float
    gross_margin_pct: float
    requires_hitl: bool
    escalation_reasons: list[str]
    human_decision: Literal["approved", "rejected"]
    override_notes: str
    final_status: str
    executive_brief: str