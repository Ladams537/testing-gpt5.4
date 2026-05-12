from __future__ import annotations

from agents.bom_cost import BOMCostAgent
from agents.signal_integrity import SignalIntegrityAgent
from tests.conftest import intentional_issue_ids, make_task


def test_bom_agent_detects_u3_cost_outlier(design):
    agent = BOMCostAgent()
    findings = agent.analyze(make_task("bom_cost"), design, {})

    assert "BOM-U3-COST" in intentional_issue_ids(findings)


def test_bom_agent_detects_u8_single_source_risk(design):
    agent = BOMCostAgent()
    findings = agent.analyze(make_task("bom_cost"), design, {})

    single_source = next(
        finding for finding in findings if finding.evidence.get("intentional_issue_id") == "BOM-U8-SINGLE-SOURCE"
    )
    assert single_source.evidence["sources"] == 1


def test_bom_agent_detects_u8_obsolescence_risk(design):
    agent = BOMCostAgent()
    findings = agent.analyze(make_task("bom_cost"), design, {})

    obsolescence = next(
        finding for finding in findings if finding.evidence.get("intentional_issue_id") == "BOM-U8-OBSOLESCENCE"
    )
    assert obsolescence.evidence["lifecycle"] == "NRND"


def test_bom_cross_review_supports_termination_fix(design):
    bom_agent = BOMCostAgent()
    si_agent = SignalIntegrityAgent()
    si_findings = si_agent.analyze(make_task("signal_integrity"), design, {})
    termination = next(
        finding for finding in si_findings if finding.evidence.get("intentional_issue_id") == "SI-CAN-TERMINATION"
    )

    comments, new_findings = bom_agent.review_peer_finding(termination, design, {})

    assert not new_findings
    assert len(comments) == 1
    assert comments[0].stance.value == "support"
