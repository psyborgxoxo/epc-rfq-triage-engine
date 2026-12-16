from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Literal
from pydantic import BaseModel, Field

DEFAULT_CONFIG_PATH = Path("config") / "lusail_vertex_prod.json"
APPROVE_TOKENS = {"", "a", "approve", "approved", "y", "yes"}


class EmailSignature(BaseModel):
    sender_name: str = ""
    title: str = ""
    phone: str = ""
    website: str = ""
    linkedin: str = ""


class CompanyProfile(BaseModel):
    legal_name: str = "Lusail Vertex Company"
    location: str = "Al Jubail, Kingdom of Saudi Arabia"
    aramco_vendor_id: str = "10121275"
    certifications: list[str] = Field(default_factory=lambda: ["ISO 9001", "ISO 14001", "ISO 45001"])
    core_services: list[str] = Field(default_factory=list)
    approved_capability_statement: str = ""
    email_signature: EmailSignature = Field(default_factory=EmailSignature)
    restricted_claims: list[str] = Field(default_factory=list)


class LeadPipelineConfig(BaseModel):
    priority_1_accounts: list[str] = Field(default_factory=lambda: ["SABIC"])
    priority_focus_accounts_ksa: list[str] = Field(default_factory=lambda: ["SABIC", "Saudi Aramco", "Samsung E&A"])
    allowed_statuses: list[str] = Field(default_factory=lambda: ["New", "Contacted", "Qualified", "Lost", "Won"])


class BoqQuotationConfig(BaseModel):
    currency: str = "SAR"
    vat_rate_pct: float = 15.0
    vat_mode: Literal["exclusive", "inclusive"] = "exclusive"
    standard_uoms: list[str] = Field(default_factory=lambda: ["Day", "Month", "Hour", "Unit", "Lot"])
    multi_sheet_enabled: bool = True
    quotation_software_export_columns: list[str] = Field(default_factory=list)


class CommercialApprovalRules(BaseModel):
    default_min_gross_margin_pct: float = 18.0
    tier_margin_overrides: dict[str, float] = Field(
        default_factory=lambda: {"1": 18.0, "2": 20.0, "3": 22.0}
    )
    executive_approval_threshold_sar: float = 500000.0
    max_quote_before_director_escalation_sar: float = 1000000.0
    require_override_reason: bool = True
    approval_hierarchy: list[str] = Field(
        default_factory=lambda: ["Estimator", "Commercial Manager", "Executive Director"]
    )


class ProductionConfig(BaseModel):
    company_profile: CompanyProfile = Field(default_factory=CompanyProfile)
    lead_pipeline: LeadPipelineConfig = Field(default_factory=LeadPipelineConfig)
    boq_and_quotation: BoqQuotationConfig = Field(default_factory=BoqQuotationConfig)
    commercial_approval_rules: CommercialApprovalRules = Field(default_factory=CommercialApprovalRules)

    def get_min_margin_for_tier(self, tier: int | None = None) -> float:
        if tier is not None:
            tier_key = str(tier)
            if tier_key in self.commercial_approval_rules.tier_margin_overrides:
                return self.commercial_approval_rules.tier_margin_overrides[tier_key]
        return self.commercial_approval_rules.default_min_gross_margin_pct

    def evaluate_guardrails(
        self,
        total_bid_sar: float,
        gross_margin_pct: float,
        tier: int | None = None,
    ) -> tuple[bool, list[str]]:
        """Return (escalate, reasons) using configured commercial thresholds."""
        reasons: list[str] = []
        min_margin = self.get_min_margin_for_tier(tier)
        rules = self.commercial_approval_rules

        if gross_margin_pct < min_margin:
            tier_label = f"Tier {tier} " if tier is not None else ""
            reasons.append(
                f"Gross margin {gross_margin_pct:.2f}% is below {tier_label}threshold of {min_margin:.1f}%."
            )

        if total_bid_sar >= rules.max_quote_before_director_escalation_sar:
            reasons.append(
                f"Total bid {total_bid_sar:,.2f} SAR meets/exceeds Executive Director cap ({rules.max_quote_before_director_escalation_sar:,.2f} SAR)."
            )
        elif total_bid_sar >= rules.executive_approval_threshold_sar:
            reasons.append(
                f"Total bid {total_bid_sar:,.2f} SAR meets/exceeds Commercial Manager threshold ({rules.executive_approval_threshold_sar:,.2f} SAR)."
            )

        return (len(reasons) > 0, reasons)


def load_production_config(config_path: str | Path | None = None) -> ProductionConfig:
    """Load and validate lusail_vertex_prod.json (BOM-safe for Windows PowerShell/Notepad)."""
    resolved = Path(config_path or os.getenv("LUSAIL_CONFIG_PATH") or DEFAULT_CONFIG_PATH)
    if not resolved.exists():
        return ProductionConfig()
    raw_data = json.loads(resolved.read_text(encoding="utf-8-sig"))
    return ProductionConfig.model_validate(raw_data)


def parse_hitl_decision(raw_input: str | None) -> Literal["approved", "rejected"]:
    """Normalize interactive CLI shorthand responses into explicit HITL decisions."""
    cleaned = (raw_input or "").strip().lower()
    return "approved" if cleaned in APPROVE_TOKENS else "rejected"
