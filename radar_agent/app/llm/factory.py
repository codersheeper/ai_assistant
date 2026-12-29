"""Chat model builders for DeepSeek and Ollama, plus health checks."""
import logging
import httpx
from langchain_ollama import ChatOllama, OllamaEmbeddings
from langchain_openai import ChatOpenAI
from ..config import LLMSettings

log = logging.getLogger(__name__)


def build_llm(settings: LLMSettings) -> ChatOpenAI | ChatOllama:
    """Build the chat model selected by settings.provider."""
    if settings.provider == "ollama":
        return ChatOllama(model=settings.ollama.chat_model, base_url=settings.ollama.base_url,
                          temperature=settings.temperature, timeout=settings.timeout,
                          keep_alive=settings.ollama.keep_alive, num_ctx=settings.ollama.num_ctx,
                          think=settings.thinking_enabled)
    return ChatOpenAI(model=settings.deepseek.chat_model, api_key=settings.deepseek.api_key,
                      base_url=settings.deepseek.base_url, temperature=settings.temperature,
                      timeout=settings.timeout,
                      extra_body={"thinking": {"type": "enabled" if settings.thinking_enabled else "disabled"}})


def build_embeddings(settings: LLMSettings) -> OllamaEmbeddings:
    return OllamaEmbeddings(model=settings.ollama.embedding_model, base_url=settings.ollama.base_url)


def check_llm(settings: LLMSettings) -> dict[str, object]:
    missing: list[str] = []
    errors: list[str] = []
    try:
        response = httpx.get(f"{settings.ollama.base_url.rstrip('/')}/api/tags", timeout=5)
        response.raise_for_status()
        ollama_models = {m["name"] for m in response.json().get("models", [])}
        required = [settings.ollama.embedding_model]
        if settings.provider == "ollama": required.append(settings.ollama.chat_model)
        missing.extend(name for name in required
                       if not any(x == name or x.split(":")[0] == name.split(":")[0] for x in ollama_models))
    except Exception as exc:
        log.warning("Ollama health check failed: %s", exc)
        errors.append(f"无法连接 Ollama：{exc}")
        missing.append(settings.ollama.embedding_model)
        if settings.provider == "ollama": missing.append(settings.ollama.chat_model)
    if settings.provider == "deepseek":
        try:
            response = httpx.get(f"{settings.deepseek.base_url.rstrip('/')}/models",
                                 headers={"Authorization": f"Bearer {settings.deepseek.api_key}"}, timeout=5)
            response.raise_for_status()
            if settings.deepseek.chat_model not in {m["id"] for m in response.json().get("data", [])}:
                missing.append(settings.deepseek.chat_model)
        except Exception as exc:
            log.warning("DeepSeek health check failed: %s", exc)
            errors.append(f"无法连接 DeepSeek：{exc}")
            missing.append(settings.deepseek.chat_model)
    if errors: return {"reachable": False, "missing": missing, "message": "；".join(errors)}
    return {"reachable": True, "missing": missing,
            "message": "" if not missing else "缺少模型：" + "、".join(missing)}
