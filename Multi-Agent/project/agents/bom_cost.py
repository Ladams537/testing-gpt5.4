from __future__ import annotations

from datetime import date

from framework.agent import BaseAgent
from framework.models import AgentProfile, ReviewStance, Severity, Task

from .catalog import HEURISTIC_CATEGORY_PRICES, PRICE_DATABASE, category_median_price
from .common import with_issue_id


class BOMCostAgent(BaseAgent):
    def __init__(self) -> None:
        super().__init__(
            AgentProfile(
                agent_id="agent.bom",
                name="BOM Cost Agent",
                domain="bom_cost",
                capabilities=["bom_cost"],
                tools=["price_database", "single_source_risk_checker", "lifecycle_estimator"],
                description="Estimates BOM cost and sourcing risk using a bundled component database.",
            )
        )

    def analyze(self, task: Task, design: dict, shared_context: dict) -> list:
        del task, shared_context
        findings = []
        current_year = date.today().year
        for line_item in design.get("bom", []):
            entry = PRICE_DATABASE.get(line_item["mpn"], {})
            category = line_item.get("category", entry.get("category", "misc"))
            unit_price = float(entry.get("unit_price_usd", HEURISTIC_CATEGORY_PRICES.get(category, 0.25)))
            median_price = category_median_price(category)
            age_years = current_year - int(entry.get("intro_year", current_year))
            alternatives = [
                {"mpn": alt, "unit_price_usd": PRICE_DATABASE.get(alt, {}).get("unit_price_usd")}
                for alt in entry.get("alternatives", [])
            ]

            if unit_price > median_price * 1.5:
                findings.append(
                    self.build_finding(
                        title=f"{line_item['refs'][0]} is a BOM cost outlier",
                        severity=Severity.WARNING,
                        category="cost_outlier",
                        description=(
                            f"{line_item['mpn']} costs ${unit_price:.2f}, materially above the ${median_price:.2f} "
                            f"category median."
                        ),
                        component_refs=line_item["refs"],
                        evidence=with_issue_id(
                            {
                                "mpn": line_item["mpn"],
                                "unit_price_usd": unit_price,
                                "category_median_usd": round(median_price, 2),
                                "suggested_alternatives": alternatives,
                            },
                            design,
                            domain="bom_cost",
                            category="cost_outlier",
                            references=line_item["refs"],
                        ),
                        recommendations=[
                            f"Evaluate lower-cost alternatives for {line_item['mpn']} without violating electrical margins.",
                        ],
                        tags=["cost"],
                    )
                )

            if int(entry.get("sources", 2)) <= 1:
                findings.append(
                    self.build_finding(
                        title=f"{line_item['refs'][0]} is single-sourced",
                        severity=Severity.WARNING,
                        category="single_source",
                        description=(
                            f"{line_item['mpn']} is only available from a single source, increasing supply continuity risk."
                        ),
                        component_refs=line_item["refs"],
                        evidence=with_issue_id(
                            {
                                "mpn": line_item["mpn"],
                                "sources": entry.get("sources", 1),
                                "suggested_alternatives": alternatives,
                            },
                            design,
                            domain="bom_cost",
                            category="single_source",
                            references=line_item["refs"],
                        ),
                        recommendations=[f"Qualify at least one alternate source or replacement for {line_item['mpn']}."],
                        tags=["sourcing"],
                    )
                )

            lifecycle = entry.get("lifecycle", "ACTIVE")
            if lifecycle in {"NRND", "OBSOLETE"} or age_years >= 12:
                severity = Severity.CRITICAL if lifecycle == "OBSOLETE" else Severity.WARNING
                findings.append(
                    self.build_finding(
                        title=f"{line_item['refs'][0]} has elevated obsolescence risk",
                        severity=severity,
                        category="obsolescence",
                        description=(
                            f"{line_item['mpn']} is {lifecycle.lower()} and has been in the market for {age_years} years."
                        ),
                        component_refs=line_item["refs"],
                        evidence=with_issue_id(
                            {
                                "mpn": line_item["mpn"],
                                "lifecycle": lifecycle,
                                "age_years": age_years,
                                "suggested_alternatives": alternatives,
                            },
                            design,
                            domain="bom_cost",
                            category="obsolescence",
                            references=line_item["refs"],
                        ),
                        recommendations=[f"Replace {line_item['mpn']} with a current-life-cycle alternative before release."],
                        tags=["lifecycle"],
                    )
                )

        return findings

    def review_peer_finding(self, finding, design: dict, shared_context: dict) -> tuple[list, list]:
        del design, shared_context
        comments = []
        if finding.domain == "signal_integrity" and finding.category == "termination":
            comments.append(
                self.build_review_comment(
                    finding_id=finding.finding_id,
                    stance=ReviewStance.SUPPORT,
                    rationale="Adding the missing termination parts has negligible cost impact and reduces field-return risk.",
                    supporting_data={"estimated_cost_delta_usd": 0.02},
                )
            )
        return comments, []
