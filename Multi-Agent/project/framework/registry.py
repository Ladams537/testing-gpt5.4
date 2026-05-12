from __future__ import annotations

from collections import defaultdict

from .agent import BaseAgent


class AgentRegistry:
    def __init__(self) -> None:
        self._agents: dict[str, BaseAgent] = {}
        self._capability_index: dict[str, list[str]] = defaultdict(list)

    def register(self, agent: BaseAgent) -> None:
        self._agents[agent.profile.agent_id] = agent
        for capability in agent.profile.capabilities:
            self._capability_index[capability].append(agent.profile.agent_id)

    def get(self, agent_id: str) -> BaseAgent:
        return self._agents[agent_id]

    def all_agents(self) -> list[BaseAgent]:
        return list(self._agents.values())

    def agent_for_capability(self, capability: str) -> BaseAgent:
        agent_ids = self._capability_index.get(capability, [])
        if not agent_ids:
            raise KeyError(f"No agent registered for capability '{capability}'")
        return self._agents[agent_ids[0]]

    def agent_ids(self) -> list[str]:
        return list(self._agents)
