"""Application facade joining perception, memory, planning and knowledge."""
from ..perception.file_input import FileInput
from ..agent.schemas import AgentResult
from ..tools.builtin.knowledge import make_search_tool


class RadarAssistant:
    def __init__(self, planner, registry, memory, knowledge, max_upload_bytes: int) -> None:
        self.planner, self.registry, self.memory, self.knowledge = planner, registry, memory, knowledge
        self.file_input = FileInput(max_upload_bytes)
    def chat(self, text: str) -> AgentResult:
        tools = self.registry.export()
        if not any(t.name == "search_knowledge" for t in tools): tools.append(make_search_tool(self.knowledge))
        history = self.memory.load(); history.append({"role": "user", "content": text})
        result = self.planner.run(history, tools)
        self.memory.append([{"role": "user", "content": text}, {"role": "assistant", "content": result.text}])
        return result
    def ingest_file(self, path): return self.knowledge.ingest([self.file_input.parse(path)])
