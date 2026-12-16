"""Synchronous FastAPI routes for local use."""
from pathlib import Path
from fastapi import FastAPI, File, HTTPException, UploadFile
from pydantic import BaseModel
from .config import get_settings
from .llm.factory import check_ollama

app = FastAPI(title="天气雷达助手")
assistant = None


class ChatRequest(BaseModel): text: str


def bind_assistant(instance) -> None:
    global assistant
    assistant = instance


@app.post("/api/chat")
def chat(request: ChatRequest):
    if assistant is None: raise HTTPException(503, "助手尚未初始化")
    return assistant.chat(request.text).model_dump()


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
