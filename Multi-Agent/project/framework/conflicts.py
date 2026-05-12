from __future__ import annotations

from uuid import uuid4

from .models import Conflict, Finding, ReviewComment, ReviewStance, Severity


DOMAIN_PRIORITY = {
    "power": 4,
    "signal_integrity": 3,
    "manufacturability": 2,
    "bom_cost": 1,
}

SEVERITY_PRIORITY = {
    Severity.CRITICAL: 3,
    Severity.WARNING: 2,
    Severity.INFO: 1,
}


class ConflictResolver:
    """Resolves disagreements without exposing agent internals to one another."""

    def resolve(self, findings: list[Finding], comments: list[ReviewComment]) -> list[Conflict]:
        finding_by_id = {finding.finding_id: finding for finding in findings}
        conflicts: list[Conflict] = []

        for comment in comments:
            if comment.stance is not ReviewStance.DISAGREE:
                continue
            finding = finding_by_id.get(comment.finding_id)
            if finding is None:
                continue
            original_priority = DOMAIN_PRIORITY.get(finding.domain, 0)
            reviewer_priority = DOMAIN_PRIORITY.get(comment.reviewer_domain, 0)
            original_severity = SEVERITY_PRIORITY.get(finding.severity, 0)
            reviewer_severity = SEVERITY_PRIORITY.get(comment.proposed_severity or finding.severity, 0)

            if reviewer_priority > original_priority or reviewer_severity > original_severity:
                resolution_owner = comment.reviewer_domain
                decision = (
                    f"Accept {comment.reviewer_domain} objection and downgrade or reject the original recommendation."
                )
                rationale = comment.rationale
            else:
                resolution_owner = finding.domain
                decision = f"Retain {finding.domain} recommendation and record the tradeoff raised by {comment.reviewer_domain}."
                rationale = (
                    f"{finding.domain.title()} carries higher review priority for this issue. "
                    f"Tradeoff noted: {comment.rationale}"
                )

            conflicts.append(
                Conflict(
                    conflict_id=str(uuid4()),
                    finding_id=finding.finding_id,
                    topic=finding.title,
                    agents=[finding.agent_id, comment.reviewer_id],
                    summary=(
                        f"{comment.reviewer_domain} disagreed with the recommendation attached to "
                        f"{finding.domain} finding '{finding.title}'."
                    ),
                    decision=decision,
                    rationale=rationale,
                    resolution_owner=resolution_owner,
                    severity=max([finding.severity, comment.proposed_severity or finding.severity], key=SEVERITY_PRIORITY.get),
                    related_comment_ids=[comment.comment_id],
                )
            )

        return conflicts
