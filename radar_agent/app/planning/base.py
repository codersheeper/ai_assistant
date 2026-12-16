"""Planner contract."""
from typing import Protocol, Sequence, Any
from ..agent.schemas import AgentResult


class Planner(Protocol):
    def run(self, messages: Sequence[Any], tools: list[Any]) -> AgentResult: ...
