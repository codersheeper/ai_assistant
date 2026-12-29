"""Typed application configuration."""
from pathlib import Path
from typing import Literal
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class DeepSeekSettings(BaseModel):
    base_url: str = "https://api.deepseek.com"
    api_key: str = Field(min_length=1)
    chat_model: str = "deepseek-flash"


class OllamaSettings(BaseModel):
    base_url: str = "http://127.0.0.1:11434"
    chat_model: str = "richardyoung/qwen3-4b-instruct-2507-abliterated:latest"
    embedding_model: str = "nomic-embed-text"
    keep_alive: str | int = "5m"  # 保持连接时间，单位秒或字符串。
    num_ctx: int = 32768  # 上下文长度，超过会被截断。


class LLMSettings(BaseModel):
    provider: Literal["deepseek", "ollama"]
    temperature: float = 0.2  # 回答的随机性。0.0 最确定，1.0 最随机。
    timeout: float = 120  # 请求超时时间，单位秒。
    thinking_enabled: bool = False  # 是否启用思考模式。
    deepseek: DeepSeekSettings = Field(default_factory=DeepSeekSettings)
    ollama: OllamaSettings = Field(default_factory=OllamaSettings)


class MemorySettings(BaseModel):
    max_turns: int = 20  # 最大对话轮数。
    persist: bool = False  # 是否持久化记忆。


class RedisSettings(BaseModel):
    """Redis connection settings; domain key decoding belongs to the service."""
    host: str = "127.0.0.1"
    port: int = 6379
    db: int = 0
    username: str | None = None
    password: str | None = None
    timeout: float = 5.0
    key_prefix: str = ""


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="RADAR_", env_nested_delimiter="__", env_file=".env", extra="ignore")
    llm: LLMSettings = Field(default_factory=LLMSettings)
    memory: MemorySettings = Field(default_factory=MemorySettings)
    redis: RedisSettings = Field(default_factory=RedisSettings)
    storage_dir: Path = Path("data")
    upload_max_bytes: int = 20 * 1024 * 1024
    max_iterations: int = 10
    chunk_size: int = 600
    chunk_overlap: int = 100


def get_settings() -> Settings:
    """Load settings from environment and optional .env."""
    return Settings()
