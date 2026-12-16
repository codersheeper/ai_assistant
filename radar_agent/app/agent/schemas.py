"""Shared agent result schemas."""
from pydantic import BaseModel, Field


class AgentResult(BaseModel):
    text: str
    artifacts: list[dict] = Field(default_factory=list)
    steps: list[dict] = Field(default_factory=list)
