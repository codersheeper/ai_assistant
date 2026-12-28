"""Conversation memory keeps tool calls and results across turns."""
import unittest
from typing import Any

from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.tools import tool

from radar_agent.app.agent.assistant import RadarAssistant
from radar_agent.app.memory.short_term import ShortTermMemory
from radar_agent.app.planning.react_planner import ReActPlanner
from radar_agent.app.tools.registry import ToolRegistry


class RecordingToolModel(FakeMessagesListChatModel):
    seen: list[list[Any]] = []

    def bind_tools(self, tools: Any, **kwargs: Any):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        self.seen.append(list(messages))
        return super()._generate(messages, stop=stop, run_manager=run_manager, **kwargs)


class DummyKnowledge:
    def search(self, query: str, top_k: int = 4):
        return []


@tool
def lookup_weather() -> str:
    """Return a fixed weather summary."""
    return "Z9571 冰雹 3 次"


class MemoryTraceTests(unittest.IsolatedAsyncioTestCase):
    def test_trim_keeps_tool_pairs_inside_remaining_turns(self):
        memory = ShortTermMemory(max_turns=1)
        memory.append([
            {"type": "human", "content": "第一轮"},
            {"type": "ai", "content": "", "tool_calls": [{"name": "lookup_weather", "args": {}, "id": "c1"}]},
            {"type": "tool", "content": "旧结果", "tool_call_id": "c1", "name": "lookup_weather"},
            {"type": "ai", "content": "第一轮回答"},
            {"type": "human", "content": "第二轮"},
            {"type": "ai", "content": "", "tool_calls": [{"name": "lookup_weather", "args": {}, "id": "c2"}]},
            {"type": "tool", "content": "新结果", "tool_call_id": "c2", "name": "lookup_weather"},
            {"type": "ai", "content": "第二轮回答"},
        ])

        stored = memory.load()
        self.assertEqual(stored[0]["content"], "第二轮")
        self.assertEqual(stored[2]["content"], "新结果")
        self.assertEqual(len(stored), 4)

    async def test_followup_turn_receives_previous_tool_result(self):
        model = RecordingToolModel(
            responses=[
                AIMessage(content="", tool_calls=[{"name": "lookup_weather", "args": {}, "id": "c1", "type": "tool_call"}]),
                AIMessage(content="Z9571 出现冰雹 3 次"),
                AIMessage(content="根据刚才的查询，冰雹 3 次"),
            ],
            seen=[],
        )
        registry = ToolRegistry()
        registry._tools["lookup_weather"] = lookup_weather
        assistant = RadarAssistant(
            ReActPlanner(model, max_iterations=6),
            registry,
            ShortTermMemory(max_turns=5),
            DummyKnowledge(),
            max_upload_bytes=1024,
        )

        first = await assistant.chat("查一下冰雹")
        history = assistant.memory.load()
        tool_results = [item for item in history if item.get("type") == "tool"]

        self.assertEqual(first.text, "Z9571 出现冰雹 3 次")
        self.assertEqual(len(tool_results), 1)
        self.assertIn("冰雹 3 次", tool_results[0]["content"])

        second = await assistant.chat("刚才查到几次")
        second_call_messages = model.seen[-1]
        self.assertEqual(second.text, "根据刚才的查询，冰雹 3 次")
        self.assertTrue(any(isinstance(message, ToolMessage) and "冰雹 3 次" in str(message.content) for message in second_call_messages))
        self.assertEqual(sum(1 for item in assistant.memory.load() if item.get("type") == "tool"), 1)


if __name__ == "__main__":
    unittest.main()
