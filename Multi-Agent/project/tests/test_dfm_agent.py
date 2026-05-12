from __future__ import annotations

from agents.dfm import DFMAnalysisAgent
from agents.signal_integrity import SignalIntegrityAgent
from tests.conftest import intentional_issue_ids, make_task


def test_dfm_agent_detects_trace_width_and_via_violations(design):
    agent = DFMAnalysisAgent()
    findings = agent.analyze(make_task("manufacturability"), design, {"findings_by_domain": {"signal_integrity": []}})

    issue_ids = intentional_issue_ids(findings)
    assert "DFM-SPI-WIDTH" in issue_ids
    assert "DFM-USB-VIA" in issue_ids


def test_dfm_agent_detects_density_and_tombstoning(design):
    agent = DFMAnalysisAgent()
    findings = agent.analyze(make_task("manufacturability"), design, {"findings_by_domain": {"signal_integrity": []}})

    issue_ids = intentional_issue_ids(findings)
    assert "DFM-U1-DENSITY" in issue_ids
    assert "DFM-R24-TOMBSTONING" in issue_ids


def test_dfm_agent_detects_panelization_and_pick_place_risks(design):
    agent = DFMAnalysisAgent()
    findings = agent.analyze(make_task("manufacturability"), design, {"findings_by_domain": {"signal_integrity": []}})

    titles = {finding.title for finding in findings}
    assert "Board outline is awkward for standard panelization" in titles
    assert "J4 is not compatible with standard pick-and-place flow" in titles


def test_dfm_cross_review_adds_reworkability_finding(design):
    dfm_agent = DFMAnalysisAgent()
    si_agent = SignalIntegrityAgent()
    si_findings = si_agent.analyze(make_task("signal_integrity"), design, {})
    termination = next(
        finding for finding in si_findings if finding.evidence.get("intentional_issue_id") == "SI-CAN-TERMINATION"
    )

    comments, new_findings = dfm_agent.review_peer_finding(termination, design, {})

    assert len(comments) == 1
    assert {finding.evidence.get("intentional_issue_id") for finding in new_findings} == {"XREV-CAN-REWORK"}
