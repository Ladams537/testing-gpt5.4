from __future__ import annotations

from typing import Any

from framework.agent import BaseAgent
from framework.models import AgentProfile, ReviewStance, Severity, Task

from .catalog import PRICE_DATABASE
from .common import calculate_rail_loads, component_interfaces, index_components, index_decoupling, index_rails, with_issue_id


class PowerAnalysisAgent(BaseAgent):
    def __init__(self) -> None:
        super().__init__(
            AgentProfile(
                agent_id="agent.power",
                name="Power Analysis Agent",
                domain="power",
                capabilities=["power_analysis"],
                tools=["rail_budget_calculator", "thermal_estimator", "decoupling_auditor"],
                description="Calculates rail loading, regulator thermal limits, and power integrity readiness.",
            )
        )

    def analyze(self, task: Task, design: dict[str, Any], shared_context: dict[str, Any]) -> list:
        del task, shared_context
        findings = []
        components = index_components(design)
        rails = index_rails(design)
        decoupling = index_decoupling(design)
        rail_loads = calculate_rail_loads(design)
        ambient_c = float(design.get("environment", {}).get("ambient_c", 25.0))

        for component in design.get("components", []):
            if component.get("type") != "regulator":
                continue
            for output in component.get("power_outputs", []):
                rail_name = output["rail"]
                load_a = rail_loads.get(rail_name, 0.0)
                max_current_a = float(output["max_current_a"])
                if load_a > max_current_a:
                    findings.append(
                        self.build_finding(
                            title=f"{rail_name} rail exceeds {component['ref']} current limit",
                            severity=Severity.CRITICAL,
                            category="rail_overload",
                            description=(
                                f"{component['ref']} must source {load_a:.3f} A on {rail_name}, "
                                f"exceeding its {max_current_a:.3f} A limit."
                            ),
                            component_refs=[component["ref"]],
                            evidence=with_issue_id(
                                {
                                    "rail": rail_name,
                                    "load_a": round(load_a, 3),
                                    "max_current_a": max_current_a,
                                    "utilization_pct": round((load_a / max_current_a) * 100.0, 1),
                                },
                                design,
                                domain="power",
                                category="rail_overload",
                                references=[rail_name, component["ref"]],
                            ),
                            recommendations=[
                                f"Increase {rail_name} supply capacity or redistribute loads away from {component['ref']}.",
                            ],
                            tags=["rail_budget"],
                        )
                    )
                elif load_a > 0.9 * max_current_a:
                    findings.append(
                        self.build_finding(
                            title=f"{rail_name} rail has limited current headroom",
                            severity=Severity.WARNING,
                            category="rail_headroom",
                            description=(
                                f"{rail_name} is loaded to {load_a:.3f} A, leaving less than 10% margin on {component['ref']}."
                            ),
                            component_refs=[component["ref"]],
                            evidence={"rail": rail_name, "load_a": round(load_a, 3), "max_current_a": max_current_a},
                            recommendations=[f"Increase margin on {rail_name} before production release."],
                            tags=["rail_budget"],
                        )
                    )

                input_rail_name = component["power_inputs"][0]["rail"]
                vin_v = float(rails[input_rail_name]["voltage_v"])
                vout_v = float(rails[rail_name]["voltage_v"])
                theta_ja = float(output["theta_ja_c_per_w"])
                max_junction_c = float(output["max_junction_c"])
                if component.get("subtype") == "buck":
                    efficiency = float(component.get("efficiency", 0.88))
                    power_loss_w = (vout_v * load_a) * ((1.0 / efficiency) - 1.0)
                else:
                    power_loss_w = max(vin_v - vout_v, 0.0) * load_a
                junction_c = ambient_c + (power_loss_w * theta_ja)
                thermal_margin_c = max_junction_c - junction_c
                if thermal_margin_c < 0:
                    severity = Severity.CRITICAL
                elif thermal_margin_c < 15:
                    severity = Severity.WARNING
                else:
                    severity = None
                if severity is not None:
                    findings.append(
                        self.build_finding(
                            title=f"{component['ref']} has insufficient thermal margin",
                            severity=severity,
                            category="thermal_margin",
                            description=(
                                f"{component['ref']} reaches {junction_c:.1f} C at {ambient_c:.1f} C ambient, "
                                f"leaving {thermal_margin_c:.1f} C margin."
                            ),
                            component_refs=[component["ref"]],
                            evidence=with_issue_id(
                                {
                                    "input_rail": input_rail_name,
                                    "output_rail": rail_name,
                                    "power_loss_w": round(power_loss_w, 3),
                                    "junction_c": round(junction_c, 1),
                                    "thermal_margin_c": round(thermal_margin_c, 1),
                                },
                                design,
                                domain="power",
                                category="thermal_margin",
                                references=[component["ref"], rail_name],
                            ),
                            recommendations=[
                                f"Reduce dissipation on {component['ref']} or replace it with a regulator that has more thermal headroom.",
                            ],
                            tags=["thermal"],
                        )
                    )

        for component in design.get("components", []):
            required_caps = component.get("required_decoupling", [])
            if not required_caps:
                continue
            for requirement in required_caps:
                key = (component["ref"], requirement["rail"])
                installed = decoupling.get(key, {"count": 0, "distance_mm": None})
                count = int(installed.get("count", 0))
                distance = installed.get("distance_mm")
                distance_violation = distance is None or float(distance) > float(requirement["max_distance_mm"])
                if count < int(requirement["count"]) or distance_violation:
                    severity = Severity.WARNING
                    if {"can", "usb", "rs485"} & set(component_interfaces(component)):
                        severity = Severity.CRITICAL
                    findings.append(
                        self.build_finding(
                            title=f"{component['ref']} lacks adequate {requirement['rail']} decoupling",
                            severity=severity,
                            category="decoupling",
                            description=(
                                f"{component['ref']} needs {requirement['count']} local capacitor(s) on {requirement['rail']} "
                                f"within {requirement['max_distance_mm']:.1f} mm, but only {count} are recorded at "
                                f"{distance if distance is not None else 'undefined'} mm."
                            ),
                            component_refs=[component["ref"]],
                            evidence=with_issue_id(
                                {
                                    "rail": requirement["rail"],
                                    "required_count": requirement["count"],
                                    "installed_count": count,
                                    "required_distance_mm": requirement["max_distance_mm"],
                                    "installed_distance_mm": distance,
                                },
                                design,
                                domain="power",
                                category="decoupling",
                                references=[component["ref"], requirement["rail"]],
                            ),
                            recommendations=[
                                f"Place the missing {requirement['rail']} decoupling capacitors closer to {component['ref']}.",
                            ],
                            tags=["power_integrity"],
                        )
                    )

        return findings

    def review_peer_finding(
        self,
        finding,
        design: dict[str, Any],
        shared_context: dict[str, Any],
    ) -> tuple[list, list]:
        del shared_context
        comments = []
        if finding.domain != "bom_cost" or finding.category != "cost_outlier":
            return comments, []

        components = index_components(design)
        rail_loads = calculate_rail_loads(design)
        for reference in finding.component_refs:
            component = components.get(reference)
            if not component or component.get("type") != "regulator":
                continue
            output = component["power_outputs"][0]
            rail_name = output["rail"]
            actual_load = rail_loads.get(rail_name, 0.0)
            for alternative in finding.evidence.get("suggested_alternatives", []):
                alt_name = alternative["mpn"]
                alt_data = PRICE_DATABASE.get(alt_name, {})
                if actual_load > float(alt_data.get("max_current_a", 0.0)):
                    comments.append(
                        self.build_review_comment(
                            finding_id=finding.finding_id,
                            stance=ReviewStance.DISAGREE,
                            rationale=(
                                f"Reject {alt_name}: {rail_name} already draws {actual_load:.3f} A, above the "
                                f"alternative's {alt_data.get('max_current_a', 0.0):.3f} A limit."
                            ),
                            supporting_data={
                                "rail": rail_name,
                                "actual_load_a": round(actual_load, 3),
                                "alternative_mpn": alt_name,
                                "alternative_max_current_a": alt_data.get("max_current_a"),
                            },
                            proposed_severity=Severity.CRITICAL,
                        )
                    )
                    return comments, []
        return comments, []
