"""Table and chart tools are streamed as AG-UI tool calls."""
import asyncio
import json
import unittest
from typing import Any

from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage
from langchain_core.tools import tool

from radar_agent.app.agent.ag_ui import stream_events
from radar_agent.app.agent.assistant import RadarAssistant
from radar_agent.app.memory.short_term import ShortTermMemory
from radar_agent.app.planning.react_planner import ReActPlanner
from radar_agent.app.tools.registry import ToolRegistry


class RecordingToolModel(FakeMessagesListChatModel):
    def bind_tools(self, tools: Any, **kwargs: Any):
        return self


class DummyKnowledge:
    def search(self, query: str, top_k: int = 4):
        return []


@tool(response_format="content_and_artifact")
def create_table(data_ref: str, title: str) -> tuple[str, dict]:
    """Create a table artifact."""
    return (f"已生成表格：{title}", {
        "type": "table",
        "title": title,
        "columns": ["站点", "次数"],
        "rows": [["Z9571", 3]],
    })


@tool
def lookup_weather() -> str:
    """Return a fixed weather summary."""
    return "Z9571 冰雹 3 次"


def parse_sse(payload: str) -> list[dict]:
    events = []
    for block in payload.split("\n\n"):
        line = block.strip()
        if line.startswith("data: "):
            events.append(json.loads(line[6:]))
    return events


class StreamRenderTests(unittest.IsolatedAsyncioTestCase):
    async def test_table_tool_emits_render_events(self):
        registry = ToolRegistry()
        registry.add(create_table)
        assistant = RadarAssistant(
            ReActPlanner(RecordingToolModel(responses=[
                AIMessage(content="", tool_calls=[{
                    "name": "create_table",
                    "args": {"data_ref": "view-1", "title": "冰雹统计"},
                    "id": "table-1",
                    "type": "tool_call",
                }]),
                AIMessage(content="Z9571 出现冰雹 3 次"),
            ]), max_iterations=6),
            registry,
            ShortTermMemory(max_turns=5),
            DummyKnowledge(),
            max_upload_bytes=1024,
        )
        chunks = [chunk async for chunk in stream_events(
            assistant, "用表格展示", "thread-1", "run-1", asyncio.Event(),
        )]
        events = parse_sse("".join(chunks))
        types = [event["type"] for event in events]

        self.assertEqual(types[0], "RUN_STARTED")
        self.assertIn("TOOL_CALL_START", types)
        self.assertIn("TOOL_CALL_RESULT", types)
        self.assertEqual(types[-1], "RUN_FINISHED")
        start = next(event for event in events if event["type"] == "TOOL_CALL_START")
        result = next(event for event in events if event["type"] == "TOOL_CALL_RESULT")
        self.assertEqual(start["toolCallName"], "create_table")
        self.assertEqual(start["toolCallId"], "table-1")
        self.assertEqual(json.loads(result["content"])["title"], "冰雹统计")
        self.assertNotIn("CUSTOM", types)

    async def test_query_tool_does_not_emit_tool_calls(self):
        registry = ToolRegistry()
        registry.add(lookup_weather)
        assistant = RadarAssistant(
            ReActPlanner(RecordingToolModel(responses=[
                AIMessage(content="", tool_calls=[{
                    "name": "lookup_weather",
                    "args": {},
                    "id": "c1",
                    "type": "tool_call",
                }]),
                AIMessage(content="Z9571 出现冰雹 3 次"),
            ]), max_iterations=6),
            registry,
            ShortTermMemory(max_turns=5),
            DummyKnowledge(),
            max_upload_bytes=1024,
        )
        chunks = [chunk async for chunk in stream_events(
            assistant, "查一下冰雹", "thread-1", "run-1", asyncio.Event(),
        )]
        types = [event["type"] for event in parse_sse("".join(chunks))]
        self.assertNotIn("TOOL_CALL_START", types)
        self.assertIn("TEXT_MESSAGE_CONTENT", types)


if __name__ == "__main__":
    unittest.main()
