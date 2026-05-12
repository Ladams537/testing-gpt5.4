from __future__ import annotations

from collections import defaultdict
from math import hypot

from framework.agent import BaseAgent
from framework.models import AgentProfile, ReviewPhase, ReviewStance, Severity, Task

from .catalog import FAB_CLASS_RULES
from .common import index_components, with_issue_id


class DFMAnalysisAgent(BaseAgent):
    def __init__(self) -> None:
        super().__init__(
            AgentProfile(
                agent_id="agent.dfm",
                name="Manufacturability Agent",
                domain="manufacturability",
                capabilities=["manufacturability"],
                tools=["fab_rule_database", "placement_density_estimator", "panelization_checker"],
                description="Applies PCB fabrication and assembly design-for-manufacture checks.",
            )
        )

    def analyze(self, task: Task, design: dict, shared_context: dict) -> list:
        findings = []
        rules = FAB_CLASS_RULES[design["fabrication"]["fab_class"]]
        routes = design.get("routing", [])

        for route in routes:
            if route.get("trace_width_mm", 0.0) < rules["min_trace_width_mm"]:
                findings.append(
                    self.build_finding(
                        title=f"{route['net']} trace width is below fab minimum",
                        severity=Severity.CRITICAL,
                        category="trace_width",
                        description=(
                            f"{route['net']} is {route['trace_width_mm']:.3f} mm wide, below the "
                            f"{rules['min_trace_width_mm']:.3f} mm requirement for {design['fabrication']['fab_class']}."
                        ),
                        net_refs=[route["net"]],
                        evidence=with_issue_id(
                            {
                                "net": route["net"],
                                "trace_width_mm": route["trace_width_mm"],
                                "required_min_width_mm": rules["min_trace_width_mm"],
                            },
                            design,
                            domain="manufacturability",
                            category="trace_width",
                            references=[route["net"]],
                        ),
                        recommendations=[f"Widen {route['net']} or move it to a fab process that supports finer geometry."],
                        tags=["fab_rules"],
                    )
                )
            if route.get("min_spacing_mm", 0.0) < rules["min_spacing_mm"]:
                findings.append(
                    self.build_finding(
                        title=f"{route['net']} spacing is below fab minimum",
                        severity=Severity.WARNING,
                        category="trace_spacing",
                        description=(
                            f"{route['net']} only maintains {route['min_spacing_mm']:.3f} mm spacing, below the "
                            f"{rules['min_spacing_mm']:.3f} mm fabrication minimum."
                        ),
                        net_refs=[route["net"]],
                        evidence={
                            "net": route["net"],
                            "min_spacing_mm": route["min_spacing_mm"],
                            "required_min_spacing_mm": rules["min_spacing_mm"],
                        },
                        recommendations=[f"Increase spacing around {route['net']} to meet fab clearance limits."],
                        tags=["fab_rules"],
                    )
                )

        for via in design.get("vias", []):
            if via.get("drill_mm", 0.0) < rules["min_drill_mm"] or via.get("annular_ring_mm", 0.0) < rules["min_annular_ring_mm"]:
                findings.append(
                    self.build_finding(
                        title=f"Via on {via['net']} violates drill or annular rules",
                        severity=Severity.CRITICAL,
                        category="via_geometry",
                        description=(
                            f"{via['net']} uses a {via['drill_mm']:.3f} mm drill and {via['annular_ring_mm']:.3f} mm annular ring, "
                            f"below the fab limits."
                        ),
                        net_refs=[via["net"]],
                        evidence=with_issue_id(
                            {
                                "net": via["net"],
                                "drill_mm": via["drill_mm"],
                                "annular_ring_mm": via["annular_ring_mm"],
                                "required_min_drill_mm": rules["min_drill_mm"],
                                "required_min_annular_ring_mm": rules["min_annular_ring_mm"],
                            },
                            design,
                            domain="manufacturability",
                            category="via_geometry",
                            references=[via["net"]],
                        ),
                        recommendations=[f"Increase via drill or pad diameter on {via['net']} to meet fab capabilities."],
                        tags=["fab_rules"],
                    )
                )

        components = index_components(design)
        density_map = self._local_component_density(components)
        for ref, local_density in density_map.items():
            component = components[ref]
            if local_density > rules["max_density_components_per_cm2"]:
                findings.append(
                    self.build_finding(
                        title=f"{ref} placement density is too high for robust assembly",
                        severity=Severity.WARNING,
                        category="placement_density",
                        description=(
                            f"The area around {ref} reaches {local_density:.1f} components/cm^2, above the "
                            f"{rules['max_density_components_per_cm2']:.1f} guideline."
                        ),
                        component_refs=[ref],
                        evidence=with_issue_id(
                            {
                                "component_ref": ref,
                                "local_density_components_per_cm2": round(local_density, 1),
                                "density_limit": rules["max_density_components_per_cm2"],
                                "si_dependency_present": "signal_integrity" in shared_context.get("findings_by_domain", {}),
                            },
                            design,
                            domain="manufacturability",
                            category="placement_density",
                            references=[ref],
                        ),
                        recommendations=[f"Spread passives away from {ref} to create assembly escape room and probe access."],
                        tags=["assembly"],
                    )
                )

            if component.get("pin_pitch_mm", 99.0) <= 0.5 and local_density > 8.5:
                findings.append(
                    self.build_finding(
                        title=f"{ref} has elevated solder-bridging risk",
                        severity=Severity.WARNING,
                        category="solder_bridging",
                        description=(
                            f"{ref} uses {component['pin_pitch_mm']:.2f} mm pitch in a congested region, raising bridging risk."
                        ),
                        component_refs=[ref],
                        evidence={"component_ref": ref, "pin_pitch_mm": component["pin_pitch_mm"], "local_density": round(local_density, 1)},
                        recommendations=[f"Open spacing around {ref} or tighten stencil/paste strategy before manufacture."],
                        tags=["assembly"],
                    )
                )

        for component in design.get("components", []):
            if component.get("package") == "0402" and component.get("pad_copper_imbalance_pct", 0.0) >= 35.0:
                findings.append(
                    self.build_finding(
                        title=f"{component['ref']} is prone to tombstoning",
                        severity=Severity.WARNING,
                        category="tombstoning",
                        description=(
                            f"{component['ref']} has {component['pad_copper_imbalance_pct']:.0f}% pad copper imbalance in a 0402 package."
                        ),
                        component_refs=[component["ref"]],
                        evidence=with_issue_id(
                            {
                                "component_ref": component["ref"],
                                "pad_copper_imbalance_pct": component["pad_copper_imbalance_pct"],
                            },
                            design,
                            domain="manufacturability",
                            category="tombstoning",
                            references=[component["ref"]],
                        ),
                        recommendations=[f"Balance copper and thermal relief around {component['ref']} to reduce tombstoning risk."],
                        tags=["assembly"],
                    )
                )
            if component.get("pick_and_place_compatible") is False:
                findings.append(
                    self.build_finding(
                        title=f"{component['ref']} is not compatible with standard pick-and-place flow",
                        severity=Severity.WARNING,
                        category="pick_and_place",
                        description=(
                            f"{component['ref']} requires manual placement or a special feeder, which breaks the standard assembly flow."
                        ),
                        component_refs=[component["ref"]],
                        evidence={"component_ref": component["ref"], "pick_and_place_compatible": False},
                        recommendations=[f"Use a compatible alternate package or plan a dedicated manual assembly step for {component['ref']}."],
                        tags=["assembly"],
                    )
                )

        board_x = float(design["board"]["dimensions_mm"]["x"])
        board_y = float(design["board"]["dimensions_mm"]["y"])
        rail = float(design["fabrication"].get("panel_rail_mm", 0.0))
        panel_x = rules["standard_panel_mm"]["x"]
        panel_y = rules["standard_panel_mm"]["y"]
        if board_x + (2 * rail) > panel_x or board_y + (2 * rail) > panel_y:
            findings.append(
                self.build_finding(
                    title="Board outline is awkward for standard panelization",
                    severity=Severity.WARNING,
                    category="panelization",
                    description=(
                        f"The board plus {rail:.1f} mm rails requires {(board_x + 2 * rail):.1f} x "
                        f"{(board_y + 2 * rail):.1f} mm, exceeding the standard {panel_x:.0f} x {panel_y:.0f} mm panel."
                    ),
                    evidence={"board_size_mm": [board_x, board_y], "required_panel_size_mm": [board_x + 2 * rail, board_y + 2 * rail]},
                    recommendations=["Adjust board outline or rail strategy so the design fits a standard assembly panel."],
                    tags=["panelization"],
                )
            )

        return findings

    def review_peer_finding(self, finding, design: dict, shared_context: dict) -> tuple[list, list]:
        del shared_context
        comments = []
        new_findings = []
        if finding.domain != "signal_integrity" or finding.category != "termination":
            return comments, new_findings

        for footprint in design.get("rework_footprints", []):
            if footprint["pair_id"] != finding.evidence.get("pair_id"):
                continue
            if footprint.get("available", False):
                comments.append(
                    self.build_review_comment(
                        finding_id=finding.finding_id,
                        stance=ReviewStance.SUPPORT,
                        rationale="Termination is missing, but there is at least a fallback footprint for rework.",
                        supporting_data={"pair_id": footprint["pair_id"]},
                    )
                )
                return comments, new_findings

            cross_finding = self.build_finding(
                title=f"{footprint['pair_id']} lacks any rework footprint for the missing termination",
                severity=Severity.WARNING,
                category="reworkability",
                description=(
                    f"{footprint['pair_id']} has no reserved footprint near the connector, so adding the missing termination "
                    f"would require a board respin rather than a simple ECO."
                ),
                net_refs=list(footprint.get("nets", [])),
                evidence=with_issue_id(
                    {
                        "pair_id": footprint["pair_id"],
                        "available": False,
                        "linked_si_finding": finding.finding_id,
                    },
                    design,
                    domain="manufacturability",
                    category="reworkability",
                    references=[footprint["pair_id"]],
                ),
                recommendations=[f"Reserve a DNI termination footprint for {footprint['pair_id']} in the next layout iteration."],
                related_findings=[finding.finding_id],
                tags=["cross_domain", "eco_risk"],
                phase=ReviewPhase.CROSS_REVIEW,
            )
            comments.append(
                self.build_review_comment(
                    finding_id=finding.finding_id,
                    stance=ReviewStance.SUPPORT,
                    rationale="The missing termination is harder to correct because no assembly-ready footprint was reserved.",
                    supporting_data={"pair_id": footprint["pair_id"]},
                    new_finding_id=cross_finding.finding_id,
                )
            )
            new_findings.append(cross_finding)
            break
        return comments, new_findings

    def _local_component_density(self, components: dict[str, dict]) -> dict[str, float]:
        density: dict[str, float] = {}
        positions = {
            ref: (
                float(component["placement"]["x_mm"]),
                float(component["placement"]["y_mm"]),
            )
            for ref, component in components.items()
            if "placement" in component
        }
        radius_mm = 6.0
        window_area_cm2 = 3.14159 * ((radius_mm / 10.0) ** 2)
        for ref, (x_pos, y_pos) in positions.items():
            neighbors = 0
            for other_ref, (other_x, other_y) in positions.items():
                if hypot(x_pos - other_x, y_pos - other_y) <= radius_mm:
                    neighbors += 1
            density[ref] = neighbors / window_area_cm2
        return density
