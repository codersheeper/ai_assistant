"""Shared agent result schemas."""
from typing import Any

from pydantic import BaseModel, Field


class AgentResult(BaseModel):
    text: str
    artifacts: list[dict] = Field(default_factory=list)
    renders: list[dict] = Field(default_factory=list)
    steps: list[dict] = Field(default_factory=list)
    messages: list[dict[str, Any]] = Field(default_factory=list)
    cancelled: bool = False
