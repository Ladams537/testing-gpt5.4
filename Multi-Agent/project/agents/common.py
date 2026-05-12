from __future__ import annotations

from collections import defaultdict
from typing import Any, Iterable


def index_components(design: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {component["ref"]: component for component in design.get("components", [])}


def index_rails(design: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {rail["name"]: rail for rail in design.get("rails", [])}


def index_decoupling(design: dict[str, Any]) -> dict[tuple[str, str], dict[str, Any]]:
    entries: dict[tuple[str, str], dict[str, Any]] = {}
    for placement in design.get("decoupling_placements", []):
        entries[(placement["component_ref"], placement["rail"])] = placement
    return entries


def calculate_rail_loads(design: dict[str, Any]) -> dict[str, float]:
    loads: dict[str, float] = defaultdict(float)
    for component in design.get("components", []):
        for power_input in component.get("power_inputs", []):
            loads[power_input["rail"]] += float(power_input.get("current_draw_a", 0.0))
    return dict(loads)


def match_intentional_issue(
    design: dict[str, Any],
    *,
    domain: str,
    category: str,
    references: Iterable[str] | None = None,
) -> str | None:
    reference_set = set(references or [])
    for issue in design.get("intentional_issues", []):
        if issue.get("domain") != domain:
            continue
        if issue.get("category") != category:
            continue
        issue_refs = set(issue.get("references", []))
        if not issue_refs or not reference_set or issue_refs & reference_set:
            return issue["issue_id"]
    return None


def with_issue_id(
    evidence: dict[str, Any],
    design: dict[str, Any],
    *,
    domain: str,
    category: str,
    references: Iterable[str] | None = None,
) -> dict[str, Any]:
    payload = dict(evidence)
    issue_id = match_intentional_issue(
        design,
        domain=domain,
        category=category,
        references=references,
    )
    if issue_id is not None:
        payload["intentional_issue_id"] = issue_id
    return payload


def component_interfaces(component: dict[str, Any]) -> list[str]:
    return [interface["type"] for interface in component.get("interfaces", [])]
