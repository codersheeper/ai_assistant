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
        if message.type == "ai":
            content = message.content.strip() if isinstance(message.content, str) else ""
            if content and message.tool_calls:
                steps.append({"type": "thought", "content": content})
            for call in message.tool_calls:
                steps.append({"type": "tool_call", "tool": call["name"], "args": call["args"]})
        elif message.type == "tool":
            steps.append({
                "type": "tool_result",
                "tool": message.name,
                "content": str(message.content)[:1500],
            })
    return steps


class ReActPlanner:
    def __init__(self, model: Any, max_iterations: int = 10) -> None:
        self.model, self.max_iterations = model, max_iterations

    async def run(self, messages: Sequence[Any], tools: list[Any]) -> AgentResult:
        agent = create_agent(model=self.model, tools=tools, system_prompt=system_prompt())
        try:
            state = await agent.ainvoke(
                {"messages": list(messages)},
                config={"recursion_limit": self.max_iterations * 2 + 1},
            )
        except Exception as exc:
            log.exception("Planner execution failed")
            text = f"执行遇到问题，请简化问题后重试。（{exc}）"
            return AgentResult(text=text, messages=[messages[-1], {"role": "assistant", "content": text}])

        all_messages = state["messages"]
        turn_messages = all_messages[len(messages) - 1:]
        answer = next(
            message.content
            for message in reversed(all_messages)
            if message.type == "ai" and isinstance(message.content, str) and not message.tool_calls
        )
        return AgentResult(
            text=answer,
            artifacts=[message.artifact for message in turn_messages if message.type == "tool" and message.artifact is not None],
            steps=_trace(turn_messages),
            messages=[
                {key: value for key, value in message.model_dump(mode="json").items() if key != "artifact"}
                for message in turn_messages
            ],
        )
