"""Native tool-calling ReAct planner."""
import logging
from typing import Any, Sequence
from langchain.agents import create_agent
from .prompts import system_prompt
from ..agent.schemas import AgentResult

log = logging.getLogger(__name__)


def _trace(messages: Sequence[Any]) -> list[dict]:
    """Record model tool selections and tool results in call order."""
    steps: list[dict] = []
    for message in messages:
        message_type = getattr(message, "type", "")
        if message_type == "ai":
            content = message.content.strip() if isinstance(message.content, str) else ""
            if content and getattr(message, "tool_calls", None):
                steps.append({"type": "thought", "content": content})
            for call in getattr(message, "tool_calls", None) or []:
                steps.append({"type": "tool_call", "tool": call.get("name", ""), "args": call.get("args", {})})
        elif message_type == "tool":
            steps.append({
                "type": "tool_result",
                "tool": getattr(message, "name", ""),
                "content": str(getattr(message, "content", ""))[:1500],
            })
    return steps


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
        answer = next((m.content for m in reversed(all_messages) if getattr(m, "type", "") == "ai" and isinstance(m.content, str) and not getattr(m, "tool_calls", None)), "")
        steps = _trace(all_messages)
        artifacts = [m.artifact for m in all_messages if getattr(m, "type", "") == "tool" and getattr(m, "artifact", None) is not None]
        return AgentResult(text=answer, artifacts=artifacts, steps=steps)
