"""Perception contracts."""
from enum import StrEnum
from pathlib import Path
from typing import Any, Protocol
from pydantic import BaseModel, Field


class InputKind(StrEnum):
    CHAT = "chat"
    FILE = "file"


class PerceivedInput(BaseModel):
    kind: InputKind
    text: str | None = None
    path: Path | None = None


class ParsedDocument(BaseModel):
    text: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class InputParser(Protocol):
    def parse(self, path: Path) -> ParsedDocument: ...
