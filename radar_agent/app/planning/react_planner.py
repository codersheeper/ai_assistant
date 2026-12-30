"""Native tool-calling ReAct planner."""
import asyncio
import json
import logging
from time import perf_counter
from typing import Any, Sequence
from uuid import uuid4

from langchain.agents import create_agent
from langchain_core.callbacks import BaseCallbackHandler

from .prompts import system_prompt
from ..agent.schemas import AgentResult

logger = logging.getLogger(__name__)


class _ExecutionTraceHandler(BaseCallbackHandler):
    def __init__(self, request_id: str) -> None:
        self.request_id = request_id
        self.started_at: dict[str, float] = {}
        self.tool_names: dict[str, str] = {}

    def on_tool_start(self, serialized: dict[str, Any], input_str: str, *, run_id, **kwargs: Any) -> None:
        run_key = str(run_id)
        self.started_at[run_key] = perf_counter()
        self.tool_names[run_key] = serialized.get("name", "unknown")
        logger.info("tool_started %s", json.dumps({
            "request_id": self.request_id,
            "tool": serialized.get("name", "unknown"),
            "input": input_str,
        }, ensure_ascii=False))

    def on_tool_end(self, output: Any, *, run_id, **kwargs: Any) -> None:
        run_key = str(run_id)
        started_at = self.started_at.pop(run_key, None)
        logger.info("tool_finished %s", json.dumps({
            "request_id": self.request_id,
            "tool": self.tool_names.pop(run_key, "unknown"),
            "result_summary": str(getattr(output, "content", output))[:1000],
            "duration_ms": round((perf_counter() - started_at) * 1000) if started_at else None,
            "status": "completed",
        }, ensure_ascii=False))

    def on_tool_error(self, error: BaseException, *, run_id, **kwargs: Any) -> None:
        run_key = str(run_id)
        started_at = self.started_at.pop(run_key, None)
        logger.error("tool_failed %s", json.dumps({
            "request_id": self.request_id,
            "tool": self.tool_names.pop(run_key, "unknown"),
            "duration_ms": round((perf_counter() - started_at) * 1000) if started_at else None,
            "error_type": type(error).__name__,
        }, ensure_ascii=False))


class ReActPlanner:
    def __init__(self, model: Any, max_iterations: int = 10) -> None:
        self.model = model
        self.max_iterations = max_iterations

    async def run(
        self,
        messages: Sequence[Any],
        tools: list[Any],
        cancel_event: asyncio.Event | None = None,
    ) -> AgentResult:
        agent = create_agent(model=self.model, tools=tools, system_prompt=system_prompt())
        request_id = uuid4().hex
        last_message = messages[-1]
        question = last_message["content"] if isinstance(last_message, dict) else last_message.content
        trace = _ExecutionTraceHandler(request_id)
        logger.info("agent_request %s", json.dumps({
            "request_id": request_id,
            "question": question,
        }, ensure_ascii=False))
        state: dict[str, Any] | None = None
        cancelled = False
        stream = agent.astream(
            {"messages": list(messages)},
            config={
                "recursion_limit": self.max_iterations * 2 + 1,
                "callbacks": [trace],
            },
            stream_mode="values",
        )
        try:
            while True:
                step_task = asyncio.create_task(stream.__anext__())
                cancel_task = asyncio.create_task(cancel_event.wait()) if cancel_event is not None else None
                waiting = {step_task} if cancel_task is None else {step_task, cancel_task}
                done, pending = await asyncio.wait(waiting, return_when=asyncio.FIRST_COMPLETED)
                for task in pending:
                    task.cancel()
                    try:
                        await task
                    except asyncio.CancelledError:
                        pass
                if cancel_task is not None and cancel_task in done and step_task not in done:
                    cancelled = True
                    break
                try:
                    state = step_task.result()
                except StopAsyncIteration:
                    break
        except Exception as exc:
            text = f"执行遇到问题，请简化问题后重试。（{exc}）"
            logger.exception("agent_failed %s", json.dumps({
                "request_id": request_id,
                "error_type": type(exc).__name__,
            }, ensure_ascii=False))
            return AgentResult(text=text, messages=[messages[-1], {"role": "assistant", "content": text}])
        finally:
            await stream.aclose()

        if cancelled:
            logger.info("agent_cancelled %s", json.dumps({"request_id": request_id}, ensure_ascii=False))
            return AgentResult(text="", cancelled=True)
        if state is None:
            text = "执行遇到问题，请简化问题后重试。"
            return AgentResult(text=text, messages=[messages[-1], {"role": "assistant", "content": text}])

        all_messages = state["messages"]
        turn_messages = all_messages[len(messages) - 1:]
        answer = next(
            message.content
            for message in reversed(all_messages)
            if message.type == "ai" and isinstance(message.content, str) and not message.tool_calls
        )
        logger.info("agent_response %s", json.dumps({
            "request_id": request_id,
            "answer": answer,
        }, ensure_ascii=False))
        tool_calls = [
            {"type": "tool_call", "tool": call["name"], "args": call["args"]}
            for message in turn_messages if message.type == "ai"
            for call in message.tool_calls
        ]
        tool_results = [
            {"type": "tool_result", "tool": message.name, "content": str(message.content)[:1000]}
            for message in turn_messages if message.type == "tool"
        ]
        calls_by_id = {
            call["id"]: call
            for message in turn_messages if message.type == "ai"
            for call in message.tool_calls
        }
        artifacts = []
        renders = []
        for message in turn_messages:
            if message.type != "tool" or message.artifact is None:
                continue
            artifacts.append(message.artifact)
            if message.name in {"create_table", "create_chart"}:
                call = calls_by_id.get(message.tool_call_id, {})
                renders.append({
                    "id": message.tool_call_id,
                    "name": message.name,
                    "args": call.get("args", {}),
                    "artifact": message.artifact,
                })
        return AgentResult(
            text=answer,
            artifacts=artifacts,
            renders=renders,
            steps=tool_calls + tool_results,
            messages=[
                {key: value for key, value in message.model_dump(mode="json").items() if key != "artifact"}
                for message in turn_messages
            ],
        )
