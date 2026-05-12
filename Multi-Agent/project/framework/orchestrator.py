from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any
from uuid import uuid4

import yaml

from agents import (
    BOMCostAgent,
    DFMAnalysisAgent,
    PowerAnalysisAgent,
    SignalIntegrityAgent,
)

from .bus import MessageBus
from .conflicts import ConflictResolver
from .models import Finding, ReviewComment, ReviewStance, Severity, Task, TaskStatus
from .registry import AgentRegistry
from .reporting import ReportBuilder


class HardwareReviewOrchestrator:
    def __init__(self) -> None:
        self.bus = MessageBus()
        self.registry = AgentRegistry()
        self.conflict_resolver = ConflictResolver()
        self.report_builder = ReportBuilder()
        self.findings: list[Finding] = []
        self.comments: list[ReviewComment] = []
        self.completed_tasks: dict[str, dict[str, Any]] = {}

        self._register_default_agents()
        self._attach_listeners()

    def _register_default_agents(self) -> None:
        for agent in [
            PowerAnalysisAgent(),
            SignalIntegrityAgent(),
            BOMCostAgent(),
            DFMAnalysisAgent(),
        ]:
            agent.attach(self.bus)
            self.registry.register(agent)

    def _attach_listeners(self) -> None:
        self.bus.subscribe("orchestrator", "finding.created", self._capture_finding)
        self.bus.subscribe("orchestrator", "review.comment", self._capture_comment)
        self.bus.subscribe("orchestrator", "task.completed", self._capture_task_completion)

    def _capture_finding(self, message, _bus) -> None:
        self.findings.append(self.registry.get(message.sender).finding_from_dict(message.payload["finding"]))

    def _capture_comment(self, message, _bus) -> None:
        payload = message.payload["comment"]
        self.comments.append(
            ReviewComment(
                comment_id=payload["comment_id"],
                finding_id=payload["finding_id"],
                reviewer_id=payload["reviewer_id"],
                reviewer_domain=payload["reviewer_domain"],
                stance=ReviewStance(payload["stance"]),
                rationale=payload["rationale"],
                supporting_data=payload.get("supporting_data", {}),
                proposed_severity=Severity(payload["proposed_severity"])
                if payload.get("proposed_severity")
                else None,
                new_finding_id=payload.get("new_finding_id"),
            )
        )

    def _capture_task_completion(self, message, _bus) -> None:
        self.completed_tasks[message.payload["task_id"]] = message.payload

    def load_design(self, path: Path) -> dict[str, Any]:
        if path.suffix.lower() in {".yaml", ".yml"}:
            return yaml.safe_load(path.read_text())
        return json.loads(path.read_text())

    def plan_tasks(self, design: dict[str, Any]) -> list[Task]:
        tasks = [
            Task(
                task_id=str(uuid4()),
                capability="power_analysis",
                description="Validate rail loading, regulator thermals, and decoupling coverage.",
                payload={"design_name": design["design_name"]},
            ),
            Task(
                task_id=str(uuid4()),
                capability="signal_integrity",
                description="Analyze routing quality, termination, skew, and crosstalk risk.",
                payload={"design_name": design["design_name"]},
            ),
            Task(
                task_id=str(uuid4()),
                capability="bom_cost",
                description="Estimate BOM cost, sourcing risk, and obsolescence exposure.",
                payload={"design_name": design["design_name"]},
            ),
            Task(
                task_id=str(uuid4()),
                capability="manufacturability",
                description="Run DFM checks using routing and placement context.",
                payload={"design_name": design["design_name"]},
                dependencies=["signal_integrity"],
            ),
        ]
        for task in tasks:
            task.assigned_agent = self.registry.agent_for_capability(task.capability).profile.agent_id
        return tasks

    def _shared_context(self) -> dict[str, Any]:
        findings_by_domain: dict[str, list[dict[str, Any]]] = {}
        for finding in self.findings:
            findings_by_domain.setdefault(finding.domain, []).append(finding.to_dict())
        return {
            "completed_tasks": self.completed_tasks,
            "findings_by_domain": findings_by_domain,
        }

    def execute(self, design: dict[str, Any]) -> dict[str, Any]:
        self.findings = []
        self.comments = []
        self.completed_tasks = {}
        tasks = self.plan_tasks(design)

        pending = list(tasks)
        completed_capabilities: set[str] = set()
        while pending:
            progressed = False
            for task in list(pending):
                if not set(task.dependencies).issubset(completed_capabilities):
                    task.status = TaskStatus.BLOCKED
                    continue
                task.status = TaskStatus.RUNNING
                self.bus.emit(
                    topic=f"task.{task.capability}",
                    sender="orchestrator",
                    recipients=[task.assigned_agent] if task.assigned_agent else None,
                    payload={
                        "task": task,
                        "design": design,
                        "shared_context": self._shared_context(),
                    },
                    correlation_id=task.task_id,
                )
                task.status = TaskStatus.COMPLETED
                completed_capabilities.add(task.capability)
                pending.remove(task)
                progressed = True
            if not progressed:
                blocked = ", ".join(task.task_id for task in pending)
                raise RuntimeError(f"Task planner stalled with unresolved dependencies: {blocked}")

        initial_findings = list(self.findings)
        for finding in initial_findings:
            recipients = [
                agent_id
                for agent_id in self.registry.agent_ids()
                if agent_id != finding.agent_id
            ]
            self.bus.emit(
                topic="review.request",
                sender="orchestrator",
                recipients=recipients,
                payload={
                    "finding": finding.to_dict(),
                    "design": design,
                    "shared_context": self._shared_context(),
                },
                correlation_id=finding.finding_id,
            )

        conflicts = self.conflict_resolver.resolve(self.findings, self.comments)
        report = self.report_builder.build(
            design=design,
            findings=self.findings,
            comments=self.comments,
            conflicts=conflicts,
            message_count=len(self.bus.history()),
        )
        return {
            "report": report,
            "findings": self.findings,
            "comments": self.comments,
            "conflicts": conflicts,
            "messages": self.bus.history(),
        }

    def generate_reports(self, design_path: Path, markdown_path: Path, json_path: Path) -> dict[str, Any]:
        design = self.load_design(design_path)
        results = self.execute(design)
        markdown = self.report_builder.to_markdown(results["report"])
        markdown_path.write_text(markdown)
        json_path.write_text(json.dumps(results["report"].to_dict(), indent=2))
        return results


def build_cli() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run the multi-agent hardware design review pipeline.")
    parser.add_argument("design_path", type=Path, help="Path to the JSON/YAML design package.")
    parser.add_argument("--markdown-out", type=Path, required=True, help="Where to write the Markdown report.")
    parser.add_argument("--json-out", type=Path, required=True, help="Where to write the JSON report.")
    return parser


def main() -> None:
    parser = build_cli()
    args = parser.parse_args()
    orchestrator = HardwareReviewOrchestrator()
    orchestrator.generate_reports(args.design_path, args.markdown_out, args.json_out)


if __name__ == "__main__":
    main()
