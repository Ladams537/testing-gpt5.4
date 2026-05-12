from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any
from uuid import uuid4

from .bus import MessageBus
from .models import AgentProfile, Finding, ReviewComment, ReviewPhase, Severity, Task


class BaseAgent(ABC):
    def __init__(self, profile: AgentProfile) -> None:
        self.profile = profile
        self.bus: MessageBus | None = None

    def attach(self, bus: MessageBus) -> None:
        self.bus = bus
        for capability in self.profile.capabilities:
            bus.subscribe(self.profile.agent_id, f"task.{capability}", self._handle_task)
        bus.subscribe(self.profile.agent_id, "review.request", self._handle_review)

    def _handle_task(self, message, bus: MessageBus) -> None:
        task = message.payload["task"]
        design = message.payload["design"]
        shared_context = message.payload.get("shared_context", {})
        findings = self.analyze(task=task, design=design, shared_context=shared_context)
        for finding in findings:
            bus.emit(
                topic="finding.created",
                sender=self.profile.agent_id,
                payload={"finding": finding.to_dict(), "task_id": task.task_id},
                correlation_id=task.task_id,
            )
        bus.emit(
            topic="task.completed",
            sender=self.profile.agent_id,
            payload={
                "task_id": task.task_id,
                "agent_id": self.profile.agent_id,
                "domain": self.profile.domain,
                "finding_ids": [finding.finding_id for finding in findings],
            },
            correlation_id=task.task_id,
        )

    def _handle_review(self, message, bus: MessageBus) -> None:
        finding_payload = message.payload["finding"]
        if finding_payload["agent_id"] == self.profile.agent_id:
            return
        design = message.payload["design"]
        shared_context = message.payload.get("shared_context", {})
        finding = self.finding_from_dict(finding_payload)
        comments, new_findings = self.review_peer_finding(
            finding=finding,
            design=design,
            shared_context=shared_context,
        )
        for comment in comments:
            bus.emit(
                topic="review.comment",
                sender=self.profile.agent_id,
                payload={"comment": comment.to_dict(), "finding_id": finding.finding_id},
                correlation_id=finding.finding_id,
            )
        for new_finding in new_findings:
            bus.emit(
                topic="finding.created",
                sender=self.profile.agent_id,
                payload={"finding": new_finding.to_dict(), "source_finding_id": finding.finding_id},
                correlation_id=finding.finding_id,
            )

    @abstractmethod
    def analyze(self, task: Task, design: dict[str, Any], shared_context: dict[str, Any]) -> list[Finding]:
        raise NotImplementedError

    def review_peer_finding(
        self,
        finding: Finding,
        design: dict[str, Any],
        shared_context: dict[str, Any],
    ) -> tuple[list[ReviewComment], list[Finding]]:
        return [], []

    def finding_from_dict(self, payload: dict[str, Any]) -> Finding:
        return Finding(
            finding_id=payload["finding_id"],
            agent_id=payload["agent_id"],
            domain=payload["domain"],
            title=payload["title"],
            severity=Severity(payload["severity"]),
            category=payload["category"],
            description=payload["description"],
            component_refs=list(payload.get("component_refs", [])),
            net_refs=list(payload.get("net_refs", [])),
            evidence=dict(payload.get("evidence", {})),
            recommendations=list(payload.get("recommendations", [])),
            related_findings=list(payload.get("related_findings", [])),
            tags=list(payload.get("tags", [])),
            phase=ReviewPhase(payload.get("phase", ReviewPhase.INITIAL.value)),
        )

    def build_finding(
        self,
        *,
        title: str,
        severity: Severity,
        category: str,
        description: str,
        component_refs: list[str] | None = None,
        net_refs: list[str] | None = None,
        evidence: dict[str, Any] | None = None,
        recommendations: list[str] | None = None,
        related_findings: list[str] | None = None,
        tags: list[str] | None = None,
        phase: ReviewPhase = ReviewPhase.INITIAL,
    ) -> Finding:
        return Finding(
            finding_id=str(uuid4()),
            agent_id=self.profile.agent_id,
            domain=self.profile.domain,
            title=title,
            severity=severity,
            category=category,
            description=description,
            component_refs=component_refs or [],
            net_refs=net_refs or [],
            evidence=evidence or {},
            recommendations=recommendations or [],
            related_findings=related_findings or [],
            tags=tags or [],
            phase=phase,
        )

    def build_review_comment(
        self,
        *,
        finding_id: str,
        stance,
        rationale: str,
        supporting_data: dict[str, Any] | None = None,
        proposed_severity: Severity | None = None,
        new_finding_id: str | None = None,
    ) -> ReviewComment:
        return ReviewComment(
            comment_id=str(uuid4()),
            finding_id=finding_id,
            reviewer_id=self.profile.agent_id,
            reviewer_domain=self.profile.domain,
            stance=stance,
            rationale=rationale,
            supporting_data=supporting_data or {},
            proposed_severity=proposed_severity,
            new_finding_id=new_finding_id,
        )
