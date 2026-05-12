from __future__ import annotations

from agents.power import PowerAnalysisAgent
from agents.signal_integrity import SignalIntegrityAgent
from tests.conftest import intentional_issue_ids, make_task


def test_signal_integrity_agent_detects_usb_impedance_issue(design):
    agent = SignalIntegrityAgent()
    findings = agent.analyze(make_task("signal_integrity"), design, {})

    assert "SI-USB-IMPEDANCE" in intentional_issue_ids(findings)


def test_signal_integrity_agent_detects_usb_skew_and_can_termination(design):
    agent = SignalIntegrityAgent()
    findings = agent.analyze(make_task("signal_integrity"), design, {})

    issue_ids = intentional_issue_ids(findings)
    assert "SI-USB-SKEW" in issue_ids
    assert "SI-CAN-TERMINATION" in issue_ids


def test_signal_integrity_agent_detects_spi_crosstalk(design):
    agent = SignalIntegrityAgent()
    findings = agent.analyze(make_task("signal_integrity"), design, {})

    crosstalk_finding = next(
        finding for finding in findings if finding.evidence.get("intentional_issue_id") == "SI-SPI-CROSSTALK"
    )
    assert "SPI_SCK" in crosstalk_finding.net_refs


def test_signal_integrity_cross_review_adds_power_noise_correlation(design):
    power_agent = PowerAnalysisAgent()
    si_agent = SignalIntegrityAgent()
    power_findings = power_agent.analyze(make_task("power_analysis"), design, {})
    decoupling_finding = next(
        finding for finding in power_findings if finding.evidence.get("intentional_issue_id") == "PWR-U8-DECOUPLING"
    )

    comments, new_findings = si_agent.review_peer_finding(decoupling_finding, design, {})

    assert len(comments) == 1
    assert comments[0].stance.value == "support"
    assert {finding.evidence.get("intentional_issue_id") for finding in new_findings} == {"XREV-U8-NOISE"}
