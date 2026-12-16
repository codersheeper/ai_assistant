from typing import Any, Protocol
from pydantic import BaseModel
from ...perception.base import ParsedDocument


class Chunk(BaseModel):
    text: str
    metadata: dict[str, Any]


class IngestReport(BaseModel):
    source_id: str
    file_name: str
    chunk_count: int
    replaced: bool = False


class KnowledgeBase(Protocol):
    def ingest(self, documents: list[ParsedDocument]) -> list[IngestReport]: ...
    def search(self, query: str, top_k: int = 4) -> list[Chunk]: ...
    def list_sources(self) -> list[dict[str, Any]]: ...
    def delete_source(self, source_id: str) -> bool: ...
