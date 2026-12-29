"""CLI entrypoint and local service composition."""
from pathlib import Path
import asyncio
from logging.config import dictConfig

from .config import get_settings
from .llm.factory import build_llm, build_embeddings, check_llm
from .planning.react_planner import ReActPlanner
from .tools.registry import registry
from .tools.store import DataStore
from .memory.short_term import ShortTermMemory
from .memory.knowledge.vector_store import LocalVectorStore
from .memory.knowledge.service import KnowledgeService
from .agent.assistant import RadarAssistant
from .services.site import SiteQueryService
from .services.strong_convection import StrongConvectionQueryService
from .tools.builtin.chart import make_chart_tool
from .tools.builtin.site import make_site_tool
from .tools.builtin.strong_convection import make_strong_convection_tool
from .tools.builtin.table import make_table_tool
from .api import bind_assistant


def build_assistant() -> RadarAssistant:
    settings = get_settings()
    settings.storage_dir.mkdir(parents=True, exist_ok=True)
    log_dir = settings.storage_dir / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    dictConfig({
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            "default": {"format": "%(asctime)s %(levelname)s %(name)s %(message)s"},
        },
        "handlers": {
            "agent_file": {
                "class": "logging.FileHandler",
                "filename": str((log_dir / "agent.log").resolve()),
                "encoding": "utf-8",
                "formatter": "default",
            },
            "console": {
                "class": "logging.StreamHandler",
                "formatter": "default",
            },
        },
        "loggers": {
            "radar_agent": {
                "handlers": ["agent_file", "console"],
                "level": "INFO",
                "propagate": False,
            },
        },
    })
    store = DataStore()
    make_strong_convection_tool(StrongConvectionQueryService(settings.redis), store)
    make_site_tool(SiteQueryService(settings.redis))
    make_chart_tool(store)
    make_table_tool(store)
    registry.discover()
    vector = LocalVectorStore(build_embeddings(settings.llm), settings.storage_dir / "vector_db")
    knowledge = KnowledgeService(vector, settings.chunk_size, settings.chunk_overlap)
    memory = ShortTermMemory(
        settings.memory.max_turns,
        settings.memory.persist,
        settings.storage_dir / "memory.json",
    )
    planner = ReActPlanner(build_llm(settings.llm), settings.max_iterations)
    return RadarAssistant(planner, registry, memory, knowledge, settings.upload_max_bytes)


def main() -> None:
    status = check_llm(get_settings().llm)
    if not status["reachable"] or status["missing"]:
        print(status["message"])
        return

    assistant = build_assistant()
    bind_assistant(assistant)
    print("天气雷达助手已启动。/file 路径 入库，/kb 查看，/kb rm 编号 删除，/clear 清空，/exit 退出。")
    while True:
        line = input("> ").strip()
        if line == "/exit":
            break
        if line == "/clear":
            assistant.memory.clear()
            print("对话记忆已清空")
            continue
        if line.startswith("/file "):
            try:
                reports = assistant.ingest_file(Path(line[6:].strip()))
                print([report.model_dump() for report in reports])
            except Exception as exc:
                print(f"入库失败：{exc}")
            continue
        if line == "/kb":
            print(assistant.knowledge.list_sources())
            continue
        if line.startswith("/kb rm "):
            sources = assistant.knowledge.list_sources()
            index = int(line[7:]) - 1
            if 0 <= index < len(sources):
                assistant.knowledge.delete_source(sources[index]["source_id"])
                print("已删除")
            else:
                print("编号无效")
            continue
        if line:
            result = asyncio.run(assistant.chat(line))
            print(result.text)


if __name__ == "__main__":
    main()
