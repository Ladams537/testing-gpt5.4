# Multi-Agent Hardware Review System

## Architecture Overview

This project implements a lightweight, message-driven multi-agent review framework under `framework/` and four specialist rule-based agents under `agents/`.

- `framework/models.py` defines the shared task, finding, review comment, conflict, and report contracts.
- `framework/bus.py` provides an in-memory pub/sub message bus so agents communicate through messages rather than direct calls.
- `framework/agent.py` gives each agent a clean lifecycle for initial analysis and cross-review.
- `framework/orchestrator.py` decomposes the PCB review into capability-based tasks, enforces dependencies, runs a review round, resolves disagreements, and emits Markdown and JSON reports.
- `framework/conflicts.py` resolves agent disagreements with domain and severity priorities, producing explicit tradeoff decisions for the final report.

The framework demonstrates genuine coordination in two ways:

1. Initial task routing is capability-based and message-bus mediated.
2. A second review round republishes findings to peer agents, which can support, challenge, or extend those findings with new cross-domain evidence.

## Agent Interaction Diagram

```mermaid
flowchart LR
    O["Orchestrator"] --> P["Task Planner"]
    P --> B["Message Bus"]
    B --> A1["Power Agent"]
    B --> A2["Signal Integrity Agent"]
    B --> A3["BOM Cost Agent"]
    B --> A4["DFM Agent"]
    A1 --> B
    A2 --> B
    A3 --> B
    A4 --> B
    B --> R["Cross-Review Round"]
    R --> A1
    R --> A2
    R --> A3
    R --> A4
    A1 --> C["Conflict Resolver"]
    A3 --> C
    B --> G["Report Builder"]
    C --> G
    G --> M["Markdown Report"]
    G --> J["JSON Report"]
```

## Findings Summary

The verified run on `test_design/pcb_design.json` produced a failing review with:

- 8 critical findings
- 25 warning findings
- 17 documented intentional issues detected
- 2 cross-review findings created after the initial pass
- 1 resolved agent conflict

Cross-review added two new findings that were not present in the first pass:

- `XREV-U8-NOISE`: Signal integrity linked missing CAN transceiver decoupling to edge-quality risk.
- `XREV-CAN-REWORK`: DFM linked the missing CAN termination to a lack of fallback rework footprints.

Conflict resolution captured a real disagreement:

- The BOM agent recommended lower-cost alternatives for `U3`.
- The power agent objected because one suggested alternative could not support the actual 3.3 V rail load.
- The resolver rejected the risky cost-down recommendation and recorded the tradeoff in the final report.

## Framework Design Decisions

- Event-driven coordination over direct orchestration calls: agents only see structured messages and findings, never each other’s internals.
- Capability registration instead of hard-coded dispatch: the orchestrator assigns tasks from declared agent capabilities and tools.
- Two-phase review: initial domain analysis first, peer review second, so cross-domain findings emerge from agent interaction rather than monolithic logic.
- Explicit conflict objects: disagreements are first-class artifacts, not hidden log lines.
- Structured report generation from shared models: Markdown and JSON are produced from the same report object to keep them aligned.

## Verification

- `pytest` result: `19 passed`
- All four agents produced domain-specific findings
- Cross-review produced new findings beyond the initial pass
- The checked-in reports in `reports/` were generated from the verified pipeline
