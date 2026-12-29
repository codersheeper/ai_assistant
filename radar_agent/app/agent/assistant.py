"""Application facade joining perception, memory, planning and knowledge."""
from pathlib import Path

from ..perception.file_input import FileInput
from ..agent.schemas import AgentResult
from ..tools.builtin.knowledge import make_search_tool


class RadarAssistant:
    def __init__(self, planner, registry, memory, knowledge, max_upload_bytes: int) -> None:
        self.planner = planner
        self.registry = registry
        self.memory = memory
        self.knowledge = knowledge
        self.file_input = FileInput(max_upload_bytes)

    async def chat(self, text: str) -> AgentResult:
        tools = self.registry.export()
        if not any(tool.name == "search_knowledge" for tool in tools):
            tools.append(make_search_tool(self.knowledge))
        history = self.memory.load()
        history.append({"role": "user", "content": text})
        result = await self.planner.run(history, tools)
        self.memory.append(result.messages)
        return result

    def ingest_file(self, path: Path):
        return self.knowledge.ingest([self.file_input.parse(path)])
