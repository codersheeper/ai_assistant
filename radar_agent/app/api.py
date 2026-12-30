"""FastAPI routes for the agent and knowledge base."""
import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from ag_ui.core import RunAgentInput
from fastapi import Body, FastAPI, File, HTTPException, UploadFile
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, Field

from .agent.ag_ui import stream_events
from .agent.assistant import RadarAssistant
from .config import get_settings
from .llm.factory import check_llm

assistant: RadarAssistant | None = None
active_runs: dict[tuple[str, str], asyncio.Event] = {}


class StopRequest(BaseModel):
    run_id: str | None = Field(default=None, alias="runId")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if assistant is None:
        from .main import build_assistant
        bind_assistant(build_assistant())
    yield


app = FastAPI(title="天气雷达助手", lifespan=lifespan)


def bind_assistant(instance: RadarAssistant) -> None:
    global assistant
    assistant = instance


@app.get("/api/copilotkit/info")
def runtime_info():
    return {
        "version": "1.0.0",
        "agents": {
            "default": {
                "name": "天气雷达助手",
                "description": "回答和解释系统的天气雷达问题，并提供查询雷达产品显示相关数据。",
            }
        },
    }


@app.post("/api/copilotkit/agent/default/run")
async def run_agent(request: RunAgentInput):
    if assistant is None:
        raise HTTPException(503, "助手尚未初始化")
    user_message = next(message for message in reversed(request.messages) if message.role == "user")
    if isinstance(user_message.content, str):
        text = user_message.content
    else:
        text = "".join(part.text for part in user_message.content if part.type == "text")

    cancel_event = asyncio.Event()
    run_key = (request.thread_id, request.run_id)
    active_runs[run_key] = cancel_event

    async def events():
        try:
            async for chunk in stream_events(
                assistant,
                text,
                request.thread_id,
                request.run_id,
                cancel_event,
            ):
                yield chunk
        finally:
            cancel_event.set()
            active_runs.pop(run_key, None)

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.post("/api/copilotkit/agent/default/stop/{thread_id}", status_code=204)
async def stop_agent(thread_id: str, request: StopRequest | None = Body(None)) -> Response:
    run_id = request.run_id if request else None
    for (active_thread_id, active_run_id), cancel_event in active_runs.items():
        if active_thread_id == thread_id and (run_id is None or run_id == active_run_id):
            cancel_event.set()
    return Response(status_code=204)


@app.post("/api/knowledge/upload")
def upload(file: UploadFile = File(...)):
    if assistant is None:
        raise HTTPException(503, "助手尚未初始化")
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in assistant.file_input.ALLOWED:
        raise HTTPException(400, "不支持的文件类型")
    settings = get_settings()
    dest = settings.storage_dir / "uploads" / Path(file.filename or "upload").name
    dest.parent.mkdir(parents=True, exist_ok=True)
    content = file.file.read(settings.upload_max_bytes + 1)
    if len(content) > settings.upload_max_bytes:
        raise HTTPException(413, "文件超过大小上限")
    dest.write_bytes(content)
    return [report.model_dump() for report in assistant.ingest_file(dest)]


@app.get("/api/knowledge/sources")
def sources():
    return assistant.knowledge.list_sources() if assistant else []


@app.delete("/api/knowledge/sources/{source_id}")
def delete_source(source_id: str):
    if assistant is None:
        return {"deleted": False}
    return {"deleted": assistant.knowledge.delete_source(source_id)}


@app.post("/api/memory/clear")
def clear_memory():
    if assistant:
        assistant.memory.clear()
    return {"ok": True}


@app.get("/api/health")
def health():
    return check_llm(get_settings().llm)
