from __future__ import annotations

from agents.bom_cost import BOMCostAgent
from agents.power import PowerAnalysisAgent
from tests.conftest import intentional_issue_ids, make_task


def test_power_agent_detects_overloaded_rails(design):
    agent = PowerAnalysisAgent()
    findings = agent.analyze(make_task("power_analysis"), design, {})

    issue_ids = intentional_issue_ids(findings)
    assert "PWR-3V3-OVERLOAD" in issue_ids
    assert "PWR-1V8-OVERLOAD" in issue_ids


def test_power_agent_detects_thermal_limit_on_u3(design):
    agent = PowerAnalysisAgent()
    findings = agent.analyze(make_task("power_analysis"), design, {})

    thermal_finding = next(
        finding for finding in findings if finding.evidence.get("intentional_issue_id") == "PWR-U3-THERMAL"
    )
    assert thermal_finding.severity.value == "critical"
    assert thermal_finding.evidence["junction_c"] > 125.0


def test_power_agent_flags_missing_can_decoupling(design):
    agent = PowerAnalysisAgent()
    findings = agent.analyze(make_task("power_analysis"), design, {})

    decoupling_finding = next(
        finding for finding in findings if finding.evidence.get("intentional_issue_id") == "PWR-U8-DECOUPLING"
    )
    assert decoupling_finding.component_refs == ["U8"]
    assert decoupling_finding.severity.value == "critical"


def test_power_agent_rejects_under_rated_bom_alternative(design):
    power_agent = PowerAnalysisAgent()
    bom_agent = BOMCostAgent()
    bom_findings = bom_agent.analyze(make_task("bom_cost"), design, {})
    u3_cost_finding = next(
        finding for finding in bom_findings if finding.evidence.get("intentional_issue_id") == "BOM-U3-COST"
    )

    comments, new_findings = power_agent.review_peer_finding(u3_cost_finding, design, {})

    assert not new_findings
    assert len(comments) == 1
    assert comments[0].stance.value == "disagree"
    assert comments[0].supporting_data["alternative_max_current_a"] == 0.5
