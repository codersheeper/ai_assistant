"""Native tool-calling ReAct planner."""
import logging
from typing import Any, Sequence
from langchain.agents import create_agent
from .prompts import system_prompt
from ..agent.schemas import AgentResult

log = logging.getLogger(__name__)


class ReActPlanner:
    def __init__(self, model: Any, max_iterations: int = 10) -> None:
        self.model, self.max_iterations = model, max_iterations

    def run(self, messages: Sequence[Any], tools: list[Any]) -> AgentResult:
        agent = create_agent(model=self.model, tools=tools, system_prompt=system_prompt())
        try:
            state = agent.invoke({"messages": list(messages)}, config={"recursion_limit": self.max_iterations * 2 + 1})
        except Exception as exc:
            log.exception("Planner execution failed")
            return AgentResult(text=f"执行遇到问题，请简化问题后重试。（{exc}）")
        all_messages = state.get("messages", [])
        answer = next((m.content for m in reversed(all_messages) if getattr(m, "type", "") == "ai" and isinstance(m.content, str)), "")
        tool_messages = [m for m in all_messages if getattr(m, "type", "") == "tool"]
        steps = [{"tool": getattr(m, "name", ""), "content": str(getattr(m, "content", ""))[:300]} for m in tool_messages]
        artifacts = [m.artifact for m in tool_messages if getattr(m, "artifact", None) is not None]
        return AgentResult(text=answer, artifacts=artifacts, steps=steps)
