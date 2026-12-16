"""Ollama builders and offline health checks."""
import logging
import httpx
from langchain_ollama import ChatOllama, OllamaEmbeddings
from ..config import LLMSettings

log = logging.getLogger(__name__)


def build_llm(settings: LLMSettings) -> ChatOllama:
    """Build local chat model; thinking mode is disabled through Ollama's think option."""
    return ChatOllama(model=settings.chat_model, base_url=settings.base_url, temperature=settings.temperature,
                      timeout=settings.timeout, keep_alive=settings.keep_alive,
                      num_ctx=settings.num_ctx, think=settings.thinking_enabled)


def build_embeddings(settings: LLMSettings) -> OllamaEmbeddings:
    return OllamaEmbeddings(model=settings.embedding_model, base_url=settings.base_url)


def check_ollama(settings: LLMSettings) -> dict[str, object]:
    try:
        response = httpx.get(f"{settings.base_url.rstrip('/')}/api/tags", timeout=5)
        response.raise_for_status()
        models = {m["name"] for m in response.json().get("models", [])}
        missing = [name for name in (settings.chat_model, settings.embedding_model)
                   if not any(x == name or x.split(":")[0] == name.split(":")[0] for x in models)]
        return {"reachable": True, "models": sorted(models), "missing": missing,
                "message": "" if not missing else "请在联网机器执行 ollama pull " + " 并 ollama pull ".join(missing) + "，再拷贝模型目录。"}
    except Exception as exc:
        log.warning("Ollama health check failed: %s", exc)
        return {"reachable": False, "models": [], "missing": [settings.chat_model, settings.embedding_model], "message": f"无法连接 Ollama：{exc}"}
