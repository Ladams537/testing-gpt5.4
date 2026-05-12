from __future__ import annotations

from collections import defaultdict

from framework.agent import BaseAgent
from framework.models import AgentProfile, ReviewPhase, ReviewStance, Severity, Task

from .common import index_components, with_issue_id


class SignalIntegrityAgent(BaseAgent):
    def __init__(self) -> None:
        super().__init__(
            AgentProfile(
                agent_id="agent.signal_integrity",
                name="Signal Integrity Agent",
                domain="signal_integrity",
                capabilities=["signal_integrity"],
                tools=["impedance_checker", "skew_estimator", "termination_auditor", "crosstalk_estimator"],
                description="Checks routing quality for high-speed and mixed-signal nets.",
            )
        )

    def analyze(self, task: Task, design: dict, shared_context: dict) -> list:
        del task, shared_context
        findings = []
        routes = design.get("routing", [])
        routes_by_pair: dict[str, list[dict]] = defaultdict(list)
        seen_termination_keys: set[str] = set()
        for route in routes:
            pair_id = route.get("pair_id")
            if pair_id:
                routes_by_pair[pair_id].append(route)

            target = route.get("target_impedance_ohm")
            actual = route.get("impedance_ohm")
            tolerance_pct = route.get("tolerance_pct", 10.0)
            if target and actual:
                mismatch_pct = abs(actual - target) / target * 100.0
                if mismatch_pct > tolerance_pct:
                    findings.append(
                        self.build_finding(
                            title=f"{route['net']} impedance deviates from target",
                            severity=Severity.WARNING,
                            category="impedance_mismatch",
                            description=(
                                f"{route['net']} is routed at {actual:.1f} ohm versus a {target:.1f} ohm target "
                                f"({mismatch_pct:.1f}% error)."
                            ),
                            net_refs=[route["net"]],
                            evidence=with_issue_id(
                                {
                                    "net": route["net"],
                                    "actual_impedance_ohm": actual,
                                    "target_impedance_ohm": target,
                                    "mismatch_pct": round(mismatch_pct, 1),
                                },
                                design,
                                domain="signal_integrity",
                                category="impedance_mismatch",
                                references=[route["net"], route.get("pair_id", route["net"])],
                            ),
                            recommendations=[
                                f"Retune stackup or trace geometry so {route['net']} meets its impedance target.",
                            ],
                            tags=["impedance"],
                        )
                    )

            if route.get("stub_length_mm", 0.0) > route.get("max_stub_length_mm", 10.0):
                findings.append(
                    self.build_finding(
                        title=f"{route['net']} has an excessive routing stub",
                        severity=Severity.WARNING,
                        category="stub_length",
                        description=(
                            f"{route['net']} includes a {route['stub_length_mm']:.1f} mm stub, exceeding the "
                            f"{route.get('max_stub_length_mm', 10.0):.1f} mm guideline."
                        ),
                        net_refs=[route["net"]],
                        evidence={"net": route["net"], "stub_length_mm": route["stub_length_mm"]},
                        recommendations=[f"Shorten the branch stub on {route['net']} or route it in-line."],
                        tags=["routing_topology"],
                    )
                )

            termination_key = route.get("pair_id", route["net"])
            if (
                route.get("termination_required")
                and not route.get("termination_present")
                and termination_key not in seen_termination_keys
            ):
                seen_termination_keys.add(termination_key)
                findings.append(
                    self.build_finding(
                        title=f"{termination_key} is missing required termination",
                        severity=Severity.CRITICAL,
                        category="termination",
                        description=(
                            f"{termination_key} requires termination for its bus topology, but no termination resistor is present."
                        ),
                        net_refs=[member["net"] for member in routes_by_pair.get(route.get("pair_id"), [route])],
                        evidence=with_issue_id(
                            {
                                "net": route["net"],
                                "pair_id": route.get("pair_id"),
                                "termination_required": True,
                                "termination_present": False,
                            },
                            design,
                            domain="signal_integrity",
                            category="termination",
                            references=[route["net"], route.get("pair_id", route["net"])],
                        ),
                        recommendations=[f"Add the required termination network for {termination_key} at the bus endpoint."],
                        tags=["termination"],
                    )
                )

            min_spacing = route.get("min_spacing_mm", 0.0)
            trace_width = route.get("trace_width_mm", 0.0)
            parallel_run = route.get("parallel_run_mm", 0.0)
            if route.get("adjacent_high_speed") and parallel_run >= 20.0 and min_spacing < max(0.25, 3 * trace_width):
                findings.append(
                    self.build_finding(
                        title=f"{route['net']} has elevated crosstalk risk",
                        severity=Severity.WARNING,
                        category="crosstalk",
                        description=(
                            f"{route['net']} runs {parallel_run:.1f} mm next to {', '.join(route['adjacent_high_speed'])} "
                            f"with only {min_spacing:.2f} mm spacing."
                        ),
                        net_refs=[route["net"], *route["adjacent_high_speed"]],
                        evidence=with_issue_id(
                            {
                                "net": route["net"],
                                "adjacent_nets": route["adjacent_high_speed"],
                                "parallel_run_mm": parallel_run,
                                "min_spacing_mm": min_spacing,
                            },
                            design,
                            domain="signal_integrity",
                            category="crosstalk",
                            references=[route["net"]],
                        ),
                        recommendations=[f"Increase spacing or change layer assignment to reduce coupling on {route['net']}."],
                        tags=["crosstalk"],
                    )
                )

        for pair_id, pair_routes in routes_by_pair.items():
            if len(pair_routes) != 2:
                continue
            skew_mm = abs(pair_routes[0]["length_mm"] - pair_routes[1]["length_mm"])
            skew_limit_mm = min(route.get("max_skew_mm", 0.75) for route in pair_routes)
            if skew_mm > skew_limit_mm:
                findings.append(
                    self.build_finding(
                        title=f"{pair_id} differential pair exceeds skew tolerance",
                        severity=Severity.CRITICAL,
                        category="diff_pair_skew",
                        description=(
                            f"{pair_id} members differ by {skew_mm:.2f} mm, exceeding the {skew_limit_mm:.2f} mm limit."
                        ),
                        net_refs=[route["net"] for route in pair_routes],
                        evidence=with_issue_id(
                            {
                                "pair_id": pair_id,
                                "skew_mm": round(skew_mm, 2),
                                "max_skew_mm": skew_limit_mm,
                            },
                            design,
                            domain="signal_integrity",
                            category="diff_pair_skew",
                            references=[pair_id],
                        ),
                        recommendations=[f"Length-match the {pair_id} pair before sign-off."],
                        tags=["differential_pair"],
                    )
                )

        return findings

    def review_peer_finding(self, finding, design: dict, shared_context: dict) -> tuple[list, list]:
        del shared_context
        comments = []
        new_findings = []
        if finding.domain != "power" or finding.category != "decoupling":
            return comments, new_findings

        components = index_components(design)
        for reference in finding.component_refs:
            component = components.get(reference)
            if component is None:
                continue
            interface_types = {interface["type"] for interface in component.get("interfaces", [])}
            if not interface_types & {"can", "rs485", "usb"}:
                continue
            nets = []
            for interface in component.get("interfaces", []):
                nets.extend(interface.get("nets", []))
            cross_review_finding = self.build_finding(
                title=f"{reference} supply decoupling gap threatens interface edge quality",
                severity=Severity.WARNING,
                category="power_noise_correlation",
                description=(
                    f"{reference} lacks local supply decoupling, increasing common-mode noise and edge distortion risk on "
                    f"{', '.join(nets)}."
                ),
                component_refs=[reference],
                net_refs=nets,
                evidence=with_issue_id(
                    {
                        "linked_power_finding": finding.finding_id,
                        "component_ref": reference,
                        "interface_types": sorted(interface_types),
                    },
                    design,
                    domain="signal_integrity",
                    category="power_noise_correlation",
                    references=[reference],
                ),
                recommendations=[f"Add the missing local decoupling at {reference} before re-evaluating bus integrity."],
                related_findings=[finding.finding_id],
                tags=["cross_domain", "power_noise"],
                phase=ReviewPhase.CROSS_REVIEW,
            )
            comments.append(
                self.build_review_comment(
                    finding_id=finding.finding_id,
                    stance=ReviewStance.SUPPORT,
                    rationale=(
                        f"The missing decoupling on {reference} also affects interface signal quality on {', '.join(nets)}."
                    ),
                    supporting_data={"component_ref": reference, "nets": nets},
                    new_finding_id=cross_review_finding.finding_id,
                )
            )
            new_findings.append(cross_review_finding)
            break
        return comments, new_findings
