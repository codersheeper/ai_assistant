"""Stop cancels an in-flight run without writing incomplete memory."""
import asyncio
import json
import socket
import threading
import time
import unittest
from typing import Any

import httpx
import uvicorn
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage
from langchain_core.tools import tool

from radar_agent.app.agent.assistant import RadarAssistant
from radar_agent.app.api import active_runs, app, bind_assistant
from radar_agent.app.memory.short_term import ShortTermMemory
from radar_agent.app.planning.react_planner import ReActPlanner
from radar_agent.app.tools.registry import ToolRegistry


class RecordingToolModel(FakeMessagesListChatModel):
    def bind_tools(self, tools: Any, **kwargs: Any):
        return self


class DummyKnowledge:
    def search(self, query: str, top_k: int = 4):
        return []


tool_started = asyncio.Event()
release_tool = asyncio.Event()
tool_started_flag = threading.Event()
tool_finished = False


def reset_tool_gates() -> None:
    global tool_started, release_tool, tool_started_flag, tool_finished
    tool_started = asyncio.Event()
    release_tool = asyncio.Event()
    tool_started_flag = threading.Event()
    tool_finished = False


@tool
async def slow_lookup() -> str:
    """Wait until the test releases the lookup."""
    global tool_finished
    tool_started.set()
    tool_started_flag.set()
    await release_tool.wait()
    tool_finished = True
    return "Z9571 冰雹 3 次"


def build_assistant(responses: list[AIMessage]) -> RadarAssistant:
    registry = ToolRegistry()
    registry.add(slow_lookup)
    return RadarAssistant(
        ReActPlanner(RecordingToolModel(responses=responses), max_iterations=6),
        registry,
        ShortTermMemory(max_turns=5),
        DummyKnowledge(),
        max_upload_bytes=1024,
    )


def parse_sse(payload: str) -> list[dict]:
    events = []
    for block in payload.split("\n\n"):
        line = block.strip()
        if line.startswith("data: "):
            events.append(json.loads(line[6:]))
    return events


class CancelRunTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        reset_tool_gates()
        active_runs.clear()

    async def test_cancel_stops_before_next_step_and_skips_memory(self):
        assistant = build_assistant([
            AIMessage(content="", tool_calls=[{"name": "slow_lookup", "args": {}, "id": "c1", "type": "tool_call"}]),
            AIMessage(content="不该再生成这句"),
        ])
        cancel_event = asyncio.Event()
        task = asyncio.create_task(assistant.chat("查一下冰雹", cancel_event=cancel_event))
        await asyncio.wait_for(tool_started.wait(), timeout=2)
        cancel_event.set()
        result = await asyncio.wait_for(task, timeout=2)

        self.assertTrue(result.cancelled)
        self.assertEqual(assistant.memory.load(), [])
        self.assertFalse(tool_finished)

    async def test_successful_chat_still_writes_memory(self):
        release_tool.set()
        assistant = build_assistant([
            AIMessage(content="", tool_calls=[{"name": "slow_lookup", "args": {}, "id": "c1", "type": "tool_call"}]),
            AIMessage(content="Z9571 出现冰雹 3 次"),
        ])
        result = await assistant.chat("查一下冰雹")

        self.assertFalse(result.cancelled)
        self.assertEqual(result.text, "Z9571 出现冰雹 3 次")
        self.assertTrue(any(item.get("type") == "tool" for item in assistant.memory.load()))


class CancelApiTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        reset_tool_gates()
        active_runs.clear()
        self.assistant = build_assistant([
            AIMessage(content="", tool_calls=[{"name": "slow_lookup", "args": {}, "id": "c1", "type": "tool_call"}]),
            AIMessage(content="不该再生成这句"),
        ])
        bind_assistant(self.assistant)

    async def test_run_streams_immediately_and_stop_finishes_cancelled(self):
        payload = {
            "threadId": "thread-1",
            "runId": "run-1",
            "messages": [{"id": "m1", "role": "user", "content": "查一下冰雹"}],
        }
        chunks: list[str] = []
        started = asyncio.Event()
        port = _free_port()
        server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
        thread = threading.Thread(target=server.run, daemon=True)
        thread.start()
        _wait_for_server(server)

        try:
            async with httpx.AsyncClient(base_url=f"http://127.0.0.1:{port}", timeout=5) as client:
                async def read_stream() -> None:
                    async with client.stream("POST", "/api/copilotkit/agent/default/run", json=payload) as response:
                        self.assertEqual(response.status_code, 200)
                        async for chunk in response.aiter_text():
                            chunks.append(chunk)
                            if "RUN_STARTED" in chunk:
                                started.set()

                reader = asyncio.create_task(read_stream())
                await asyncio.wait_for(started.wait(), timeout=2)
                self.assertTrue(tool_started_flag.wait(timeout=2), "工具步骤没有开始")
                stop = await client.post(
                    "/api/copilotkit/agent/default/stop/thread-1",
                    json={"runId": "run-1"},
                )
                self.assertEqual(stop.status_code, 204)
                await asyncio.wait_for(reader, timeout=3)
        finally:
            server.should_exit = True
            thread.join(timeout=2)

        events = parse_sse("".join(chunks))
        types = [event["type"] for event in events]
        self.assertEqual(types[0], "RUN_STARTED")
        self.assertEqual(types[-1], "RUN_FINISHED")
        self.assertEqual(events[-1]["outcome"], {"type": "cancelled"})
        self.assertNotIn("TEXT_MESSAGE_CONTENT", types)
        self.assertEqual(self.assistant.memory.load(), [])
        self.assertFalse(tool_finished)

    async def test_successful_run_still_returns_answer(self):
        release_tool.set()
        self.assistant = build_assistant([
            AIMessage(content="", tool_calls=[{"name": "slow_lookup", "args": {}, "id": "c1", "type": "tool_call"}]),
            AIMessage(content="Z9571 出现冰雹 3 次"),
        ])
        bind_assistant(self.assistant)
        payload = {
            "threadId": "thread-2",
            "runId": "run-2",
            "messages": [{"id": "m2", "role": "user", "content": "查一下冰雹"}],
        }
        port = _free_port()
        server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
        thread = threading.Thread(target=server.run, daemon=True)
        thread.start()
        _wait_for_server(server)
        try:
            async with httpx.AsyncClient(base_url=f"http://127.0.0.1:{port}", timeout=5) as client:
                response = await client.post("/api/copilotkit/agent/default/run", json=payload)
        finally:
            server.should_exit = True
            thread.join(timeout=2)

        events = parse_sse(response.text)
        types = [event["type"] for event in events]
        self.assertEqual(types[0], "RUN_STARTED")
        self.assertIn("TEXT_MESSAGE_CONTENT", types)
        self.assertEqual(events[-1]["type"], "RUN_FINISHED")
        self.assertNotIn("outcome", events[-1])
        self.assertTrue(any(item.get("type") == "tool" for item in self.assistant.memory.load()))


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _wait_for_server(server: uvicorn.Server, timeout: float = 2) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if server.started:
            return
        time.sleep(0.02)
    raise TimeoutError("测试服务没有启动")


if __name__ == "__main__":
    unittest.main()
