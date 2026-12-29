"""Knowledge ingestion, replacement and retrieval."""
import json
import logging
from uuid import uuid4
from .base import IngestReport, Chunk
from .chunking import split_document

logger = logging.getLogger(__name__)


class KnowledgeService:
    def __init__(self, vector_store, chunk_size: int = 600, overlap: int = 100) -> None:
        self.vector_store = vector_store
        self.chunk_size = chunk_size
        self.overlap = overlap

    def ingest(self, documents) -> list[IngestReport]:
        reports = []
        for doc in documents:
            digest = doc.metadata["file_hash"]
            old = next((source for source in self.list_sources() if source["file_hash"] == digest), None)
            source_id = old["source_id"] if old else uuid4().hex
            meta = {**doc.metadata, "source_id": source_id}
            chunks = split_document(doc.text, meta, self.chunk_size, self.overlap)
            self.vector_store.replace_source(source_id, chunks)
            reports.append(IngestReport(
                source_id=source_id,
                file_name=doc.metadata["file_name"],
                chunk_count=len(chunks),
                replaced=old is not None,
            ))
            logger.info("knowledge_ingested %s", json.dumps({
                "source": doc.metadata["file_name"],
                "chunks": len(chunks),
                "replaced": old is not None,
            }, ensure_ascii=False))
        return reports

    def search(self, query: str, top_k: int = 4) -> list[Chunk]:
        found = self.vector_store.search(query, top_k)
        logger.info("knowledge_searched %s", json.dumps({"query": query, "count": len(found)}, ensure_ascii=False))
        return found

    def list_sources(self) -> list[dict]:
        return self.vector_store.list_sources()

    def delete_source(self, source_id: str) -> bool:
        return self.vector_store.delete_source(source_id)
