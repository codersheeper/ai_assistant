"""Synchronous FastAPI routes for local use."""
import asyncio
from pathlib import Path

from ag_ui.core import RunAgentInput
from fastapi import Body, FastAPI, File, HTTPException, UploadFile
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel

from .agent.ag_ui import stream_events
from .config import get_settings
from .llm.factory import check_ollama

app = FastAPI(title="天气雷达助手")
assistant = None
active_runs: dict[str, tuple[str, asyncio.Task]] = {}


class StopRequest(BaseModel):
    runId: str | None = None


@app.on_event("startup")
def initialize_assistant() -> None:
    if assistant is None:
        from .main import build_assistant

        bind_assistant(build_assistant())


def bind_assistant(instance) -> None:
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
    text = user_message.content if isinstance(user_message.content, str) else "".join(
        part.text for part in user_message.content if part.type == "text"
    )
    task = asyncio.current_task()
    active_runs[request.thread_id] = (request.run_id, task)
    try:
        result = await assistant.chat(text)
    finally:
        if active_runs.get(request.thread_id, (None, None))[1] is task:
            active_runs.pop(request.thread_id)
    return StreamingResponse(
        stream_events(result, request.thread_id, request.run_id),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.post("/api/copilotkit/agent/default/stop/{thread_id}", status_code=204)
async def stop_agent(thread_id: str, request: StopRequest | None = Body(None)) -> Response:
    run = active_runs.get(thread_id)
    if run and (request is None or request.runId is None or request.runId == run[0]):
        run[1].cancel()
    return Response(status_code=204)


@app.post("/api/knowledge/upload")
def upload(file: UploadFile = File(...)):
    if assistant is None: raise HTTPException(503, "助手尚未初始化")
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in assistant.file_input.ALLOWED: raise HTTPException(400, "不支持的文件类型")
    settings = get_settings()
    dest = settings.storage_dir / "uploads" / Path(file.filename or "upload").name
    dest.parent.mkdir(parents=True, exist_ok=True)
    content = file.file.read(settings.upload_max_bytes + 1)
    if len(content) > settings.upload_max_bytes: raise HTTPException(413, "文件超过大小上限")
    dest.write_bytes(content)
    return [r.model_dump() for r in assistant.ingest_file(dest)]


@app.get("/api/knowledge/sources")
def sources(): return assistant.knowledge.list_sources() if assistant else []


@app.delete("/api/knowledge/sources/{source_id}")
def delete_source(source_id: str): return {"deleted": assistant.knowledge.delete_source(source_id)} if assistant else {"deleted": False}


@app.post("/api/memory/clear")
def clear_memory():
    if assistant: assistant.memory.clear()
    return {"ok": True}


@app.get("/api/health")
def health(): return check_ollama(get_settings().llm)
