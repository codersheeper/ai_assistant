"""CLI entrypoint and local service composition."""
from pathlib import Path
import logging
from .config import get_settings
from .llm.factory import build_llm, build_embeddings, check_ollama
from .planning.react_planner import ReActPlanner
from .tools.registry import registry
from .tools import builtin  # noqa: F401
from .memory.short_term import ShortTermMemory
from .memory.knowledge.vector_store import LocalVectorStore
from .memory.knowledge.service import KnowledgeService
from .agent.assistant import RadarAssistant
from .services.site import SiteQueryService
from .services.strong_convection import StrongConvectionQueryService
from .tools.builtin.site import make_site_tool
from .tools.builtin.strong_convection import make_strong_convection_tool
from .api import bind_assistant


def build_assistant() -> RadarAssistant:
    settings = get_settings(); settings.storage_dir.mkdir(parents=True, exist_ok=True)
    strong_convection_service = StrongConvectionQueryService(settings.redis)
    make_strong_convection_tool(strong_convection_service)
    make_site_tool(SiteQueryService(settings.redis))
    registry.discover()
    vector = LocalVectorStore(build_embeddings(settings.llm), settings.storage_dir / "vector_db")
    knowledge = KnowledgeService(vector, settings.chunk_size, settings.chunk_overlap)
    memory = ShortTermMemory(settings.memory.max_turns, settings.memory.persist, settings.storage_dir / "memory.json")
    return RadarAssistant(ReActPlanner(build_llm(settings.llm), settings.max_iterations), registry, memory, knowledge, settings.upload_max_bytes)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    status = check_ollama(get_settings().llm)
    if not status["reachable"] or status["missing"]: print(status["message"]); return
    assistant = build_assistant(); bind_assistant(assistant)
    print("天气雷达助手已启动。/file 路径 入库，/kb 查看，/kb rm 编号 删除，/clear 清空，/exit 退出。")
    while True:
        line = input("> ").strip()
        if line == "/exit": break
        if line == "/clear": assistant.memory.clear(); print("对话记忆已清空"); continue
        if line.startswith("/file "):
            try: print([r.model_dump() for r in assistant.ingest_file(Path(line[6:].strip()))])
            except Exception as exc: print(f"入库失败：{exc}")
            continue
        if line == "/kb": print(assistant.knowledge.list_sources()); continue
        if line.startswith("/kb rm "):
            sources = assistant.knowledge.list_sources(); index = int(line[7:]) - 1
            if 0 <= index < len(sources): assistant.knowledge.delete_source(sources[index]["source_id"]); print("已删除")
            else: print("编号无效")
            continue
        if line:
            result = assistant.chat(line); print(result.text)


if __name__ == "__main__": main()
