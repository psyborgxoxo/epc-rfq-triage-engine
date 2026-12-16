import json
from src.config_loader import load_production_config, parse_hitl_decision


def test_loads_default_lusail_vertex_prod_json():
    cfg = load_production_config()
    assert cfg.company_profile.legal_name == "Lusail Vertex Company"
    assert cfg.company_profile.aramco_vendor_id == "10121275"
    assert "SABIC" in cfg.lead_pipeline.priority_1_accounts
    assert cfg.commercial_approval_rules.default_min_gross_margin_pct == 18.0
    assert cfg.commercial_approval_rules.executive_approval_threshold_sar == 500000.0


def test_tier_margin_overrides():
    cfg = load_production_config()
    assert cfg.get_min_margin_for_tier(1) == 18.0
    assert cfg.get_min_margin_for_tier(2) == 20.0
    assert cfg.get_min_margin_for_tier(3) == 22.0
    assert cfg.get_min_margin_for_tier(None) == 18.0


def test_guardrail_escalation_rules():
    cfg = load_production_config()
    escalate_ok, reasons_ok = cfg.evaluate_guardrails(total_bid_sar=250000.0, gross_margin_pct=21.5, tier=1)
    assert escalate_ok is False
    assert reasons_ok == []

    escalate_low_t2, reasons_low_t2 = cfg.evaluate_guardrails(total_bid_sar=250000.0, gross_margin_pct=19.0, tier=2)
    assert escalate_low_t2 is True
    assert any("Tier 2 threshold of 20.0%" in r for r in reasons_low_t2)

    escalate_dir, reasons_dir = cfg.evaluate_guardrails(total_bid_sar=1250000.0, gross_margin_pct=24.0, tier=1)
    assert escalate_dir is True
    assert any("Executive Director cap" in r for r in reasons_dir)


def test_custom_config_override(tmp_path):
    custom_file = tmp_path / "custom_prod.json"
    custom_file.write_text(
        json.dumps(
            {
                "commercial_approval_rules": {
                    "default_min_gross_margin_pct": 16.5,
                    "executive_approval_threshold_sar": 750000.0,
                }
            }
        ),
        encoding="utf-8",
    )
    cfg = load_production_config(custom_file)
    assert cfg.commercial_approval_rules.default_min_gross_margin_pct == 16.5
    assert cfg.commercial_approval_rules.executive_approval_threshold_sar == 750000.0


def test_parse_hitl_decision_shorthand():
    for token in ["", "a", "A", "approve", "Approved", "y", "YES"]:
        assert parse_hitl_decision(token) == "approved"
    for token in ["r", "reject", "rejected", "n", "no", "cancel"]:
        assert parse_hitl_decision(token) == "rejected"
