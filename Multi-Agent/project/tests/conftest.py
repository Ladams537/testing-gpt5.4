from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from framework.models import Task  # noqa: E402
from framework.orchestrator import HardwareReviewOrchestrator  # noqa: E402


@pytest.fixture
def project_root() -> Path:
    return PROJECT_ROOT


@pytest.fixture
def design(project_root: Path) -> dict:
    return json.loads((project_root / "test_design" / "pcb_design.json").read_text())


@pytest.fixture
def orchestrator() -> HardwareReviewOrchestrator:
    return HardwareReviewOrchestrator()


def make_task(capability: str) -> Task:
    return Task(task_id=f"test-{capability}", capability=capability, description=f"Test {capability}", payload={})


def intentional_issue_ids(findings) -> set[str]:
    return {
        finding.evidence["intentional_issue_id"]
        for finding in findings
        if finding.evidence.get("intentional_issue_id")
    }
