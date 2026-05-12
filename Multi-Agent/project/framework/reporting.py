from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone

from .conflicts import DOMAIN_PRIORITY, SEVERITY_PRIORITY
from .models import Conflict, Finding, ReviewComment, ReviewPhase, ReviewReport, Severity


class ReportBuilder:
    def build(
        self,
        *,
        design: dict,
        findings: list[Finding],
        comments: list[ReviewComment],
        conflicts: list[Conflict],
        message_count: int,
    ) -> ReviewReport:
        domains: dict[str, list[Finding]] = defaultdict(list)
        for finding in findings:
            domains[finding.domain].append(finding)
        for domain_findings in domains.values():
            domain_findings.sort(
                key=lambda finding: (
                    -SEVERITY_PRIORITY[finding.severity],
                    finding.title,
                )
            )

        critical_issue_count = sum(1 for finding in findings if finding.severity is Severity.CRITICAL)
        warning_issue_count = sum(1 for finding in findings if finding.severity is Severity.WARNING)
        cross_review_count = sum(1 for finding in findings if finding.phase is ReviewPhase.CROSS_REVIEW)
        status = "fail" if critical_issue_count else "pass"

        correlated_findings = [
            finding
            for finding in findings
            if finding.related_findings or finding.phase is ReviewPhase.CROSS_REVIEW
        ]
        cross_domain_correlations = [
            {
                "finding_id": finding.finding_id,
                "domain": finding.domain,
                "title": finding.title,
                "related_findings": finding.related_findings,
                "description": finding.description,
            }
            for finding in correlated_findings
        ]

        prioritized_actions = self._prioritize_actions(findings, conflicts)

        report = ReviewReport(
            design_name=design["design_name"],
            generated_at=datetime.now(timezone.utc).isoformat(),
            status=status,
            executive_summary={
                "status": status,
                "critical_issue_count": critical_issue_count,
                "warning_issue_count": warning_issue_count,
                "info_issue_count": sum(1 for finding in findings if finding.severity is Severity.INFO),
                "cross_review_new_findings": cross_review_count,
                "total_messages_exchanged": message_count,
            },
            domains={
                domain: [finding.to_dict() for finding in domain_findings]
                for domain, domain_findings in sorted(domains.items())
            },
            cross_domain_correlations=cross_domain_correlations,
            conflicts=[conflict.to_dict() for conflict in conflicts],
            prioritized_actions=prioritized_actions,
            metadata={
                "review_comments": [comment.to_dict() for comment in comments],
                "intentional_issues": design.get("intentional_issues", []),
            },
        )
        return report

    def to_markdown(self, report: ReviewReport) -> str:
        lines = [
            f"# Hardware Review Report: {report.design_name}",
            "",
            "## Executive Summary",
            f"- Status: **{report.executive_summary['status'].upper()}**",
            f"- Critical issues: **{report.executive_summary['critical_issue_count']}**",
            f"- Warnings: **{report.executive_summary['warning_issue_count']}**",
            f"- New cross-review findings: **{report.executive_summary['cross_review_new_findings']}**",
            f"- Messages exchanged: **{report.executive_summary['total_messages_exchanged']}**",
            "",
        ]

        for domain, findings in report.domains.items():
            lines.append(f"## {domain.replace('_', ' ').title()} Findings")
            if not findings:
                lines.append("- No findings.")
                lines.append("")
                continue
            for finding in findings:
                lines.append(
                    f"- [{finding['severity']}] **{finding['title']}** "
                    f"(`{finding['finding_id']}`)"
                )
                lines.append(f"  {finding['description']}")
                if finding["recommendations"]:
                    lines.append(f"  Recommendation: {finding['recommendations'][0]}")
            lines.append("")

        lines.append("## Cross-Domain Correlations")
        if report.cross_domain_correlations:
            for correlation in report.cross_domain_correlations:
                lines.append(
                    f"- **{correlation['title']}** links findings {', '.join(correlation['related_findings']) or 'within cross-review'}."
                )
                lines.append(f"  {correlation['description']}")
        else:
            lines.append("- None recorded.")
        lines.append("")

        lines.append("## Conflict Resolution")
        if report.conflicts:
            for conflict in report.conflicts:
                lines.append(f"- **{conflict['topic']}**")
                lines.append(f"  Decision: {conflict['decision']}")
                lines.append(f"  Rationale: {conflict['rationale']}")
        else:
            lines.append("- No agent disagreements required resolution.")
        lines.append("")

        lines.append("## Recommended Actions")
        for action in report.prioritized_actions:
            lines.append(
                f"{action['priority']}. [{action['severity']}] {action['action']} "
                f"({action['domain']})"
            )
        lines.append("")
        return "\n".join(lines)

    def _prioritize_actions(self, findings: list[Finding], conflicts: list[Conflict]) -> list[dict]:
        actions: list[dict] = []
        seen: set[tuple[str, str]] = set()
        ranked_findings = sorted(
            findings,
            key=lambda finding: (
                -SEVERITY_PRIORITY[finding.severity],
                -DOMAIN_PRIORITY.get(finding.domain, 0),
                finding.title,
            ),
        )
        priority = 1
        for finding in ranked_findings:
            for recommendation in finding.recommendations:
                key = (finding.domain, recommendation)
                if key in seen:
                    continue
                seen.add(key)
                actions.append(
                    {
                        "priority": priority,
                        "severity": finding.severity.value,
                        "domain": finding.domain,
                        "finding_id": finding.finding_id,
                        "action": recommendation,
                    }
                )
                priority += 1
                break
        for conflict in conflicts:
            actions.append(
                {
                    "priority": priority,
                    "severity": conflict.severity.value,
                    "domain": "conflict_resolution",
                    "finding_id": conflict.finding_id,
                    "action": conflict.decision,
                }
            )
            priority += 1
        return actions
