from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any


class Severity(str, Enum):
    CRITICAL = "critical"
    WARNING = "warning"
    INFO = "info"


class TaskStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    BLOCKED = "blocked"


class ReviewPhase(str, Enum):
    INITIAL = "initial"
    CROSS_REVIEW = "cross_review"


class ReviewStance(str, Enum):
    SUPPORT = "support"
    DISAGREE = "disagree"
    NEUTRAL = "neutral"


@dataclass(slots=True)
class AgentProfile:
    agent_id: str
    name: str
    domain: str
    capabilities: list[str]
    tools: list[str]
    description: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class Task:
    task_id: str
    capability: str
    description: str
    payload: dict[str, Any]
    dependencies: list[str] = field(default_factory=list)
    assigned_agent: str | None = None
    status: TaskStatus = TaskStatus.PENDING
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "capability": self.capability,
            "description": self.description,
            "payload": self.payload,
            "dependencies": self.dependencies,
            "assigned_agent": self.assigned_agent,
            "status": self.status.value,
            "metadata": self.metadata,
        }


@dataclass(slots=True)
class Message:
    message_id: str
    topic: str
    sender: str
    payload: dict[str, Any]
    recipients: list[str] | None = None
    correlation_id: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class Finding:
    finding_id: str
    agent_id: str
    domain: str
    title: str
    severity: Severity
    category: str
    description: str
    component_refs: list[str] = field(default_factory=list)
    net_refs: list[str] = field(default_factory=list)
    evidence: dict[str, Any] = field(default_factory=dict)
    recommendations: list[str] = field(default_factory=list)
    related_findings: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    phase: ReviewPhase = ReviewPhase.INITIAL

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["severity"] = self.severity.value
        data["phase"] = self.phase.value
        return data


@dataclass(slots=True)
class ReviewComment:
    comment_id: str
    finding_id: str
    reviewer_id: str
    reviewer_domain: str
    stance: ReviewStance
    rationale: str
    supporting_data: dict[str, Any] = field(default_factory=dict)
    proposed_severity: Severity | None = None
    new_finding_id: str | None = None

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["stance"] = self.stance.value
        if self.proposed_severity is not None:
            data["proposed_severity"] = self.proposed_severity.value
        return data


@dataclass(slots=True)
class Conflict:
    conflict_id: str
    finding_id: str
    topic: str
    agents: list[str]
    summary: str
    decision: str
    rationale: str
    resolution_owner: str
    severity: Severity
    related_comment_ids: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["severity"] = self.severity.value
        return data


@dataclass(slots=True)
class ReviewReport:
    design_name: str
    generated_at: str
    status: str
    executive_summary: dict[str, Any]
    domains: dict[str, list[dict[str, Any]]]
    cross_domain_correlations: list[dict[str, Any]]
    conflicts: list[dict[str, Any]]
    prioritized_actions: list[dict[str, Any]]
    metadata: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
