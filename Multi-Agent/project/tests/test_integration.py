from __future__ import annotations

import json
from pathlib import Path

from framework.orchestrator import HardwareReviewOrchestrator


def test_full_pipeline_detects_documented_issues_and_cross_review(project_root, design):
    orchestrator = HardwareReviewOrchestrator()
    results = orchestrator.execute(design)
    report = results["report"].to_dict()

    found_issue_ids = {
        finding["evidence"]["intentional_issue_id"]
        for findings in report["domains"].values()
        for finding in findings
        if finding["evidence"].get("intentional_issue_id")
    }
    expected_issue_ids = {issue["issue_id"] for issue in design["intentional_issues"]}
    cross_review_issue_ids = {
        finding["evidence"]["intentional_issue_id"]
        for findings in report["domains"].values()
        for finding in findings
        if finding["phase"] == "cross_review" and finding["evidence"].get("intentional_issue_id")
    }

    assert expected_issue_ids.issubset(found_issue_ids)
    assert report["executive_summary"]["cross_review_new_findings"] >= 1
    assert cross_review_issue_ids == {"XREV-CAN-REWORK", "XREV-U8-NOISE"}
    assert len(report["conflicts"]) >= 1


def test_generated_reports_are_internally_consistent(project_root):
    orchestrator = HardwareReviewOrchestrator()
    design_path = project_root / "test_design" / "pcb_design.json"
    tmp_markdown = project_root / "tests" / "_tmp_review.md"
    tmp_json = project_root / "tests" / "_tmp_review.json"
    try:
        orchestrator.generate_reports(design_path, tmp_markdown, tmp_json)
        markdown = tmp_markdown.read_text()
        report = json.loads(tmp_json.read_text())

        assert report["design_name"] in markdown
        assert f"Critical issues: **{report['executive_summary']['critical_issue_count']}**" in markdown
        assert f"New cross-review findings: **{report['executive_summary']['cross_review_new_findings']}**" in markdown
        for conflict in report["conflicts"]:
            assert conflict["topic"] in markdown
            assert conflict["decision"] in markdown
        for domain, findings in report["domains"].items():
            assert domain.replace("_", " ").title() in markdown
            for finding in findings:
                assert finding["title"] in markdown
    finally:
        if tmp_markdown.exists():
            tmp_markdown.unlink()
        if tmp_json.exists():
            tmp_json.unlink()


def test_checked_in_reports_match_current_pipeline_summary(project_root):
    orchestrator = HardwareReviewOrchestrator()
    design = json.loads((project_root / "test_design" / "pcb_design.json").read_text())
    fresh_report = orchestrator.execute(design)["report"].to_dict()
    persisted_report = json.loads((project_root / "reports" / "review_report.json").read_text())

    assert persisted_report["status"] == fresh_report["status"]
    assert persisted_report["executive_summary"]["critical_issue_count"] == fresh_report["executive_summary"]["critical_issue_count"]
    assert persisted_report["executive_summary"]["warning_issue_count"] == fresh_report["executive_summary"]["warning_issue_count"]
    assert persisted_report["executive_summary"]["cross_review_new_findings"] == fresh_report["executive_summary"]["cross_review_new_findings"]
    assert {
        finding["evidence"]["intentional_issue_id"]
        for findings in persisted_report["domains"].values()
        for finding in findings
        if finding["evidence"].get("intentional_issue_id")
    } == {
        finding["evidence"]["intentional_issue_id"]
        for findings in fresh_report["domains"].values()
        for finding in findings
        if finding["evidence"].get("intentional_issue_id")
    }
