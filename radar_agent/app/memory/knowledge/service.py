"""Knowledge ingestion, replacement and retrieval."""
import logging
from uuid import uuid4
from .base import KnowledgeBase, IngestReport, Chunk
from .chunking import split_document

log = logging.getLogger(__name__)


class KnowledgeService:
    def __init__(self, vector_store, chunk_size: int = 600, overlap: int = 100) -> None:
        self.vector_store, self.chunk_size, self.overlap = vector_store, chunk_size, overlap
    def ingest(self, documents) -> list[IngestReport]:
        reports = []
        for doc in documents:
            print(f"ingesting {doc.metadata['file_name']}")
            digest = doc.metadata["file_hash"]
            old = next((s for s in self.list_sources() if s["file_hash"] == digest), None)
            source_id = old["source_id"] if old else uuid4().hex
            meta = {**doc.metadata, "source_id": source_id}
            chunks = split_document(doc.text, meta, self.chunk_size, self.overlap)
            self.vector_store.replace_source(source_id, chunks)
            reports.append(IngestReport(source_id=source_id, file_name=doc.metadata["file_name"], chunk_count=len(chunks), replaced=old is not None))
            log.info("knowledge_ingested", extra={"source": doc.metadata["file_name"], "chunks": len(chunks), "replaced": old is not None})
        return reports
    def search(self, query: str, top_k: int = 4) -> list[Chunk]:
        found = self.vector_store.search(query, top_k)
        print("knowledge_searched", {"query": query, "count": len(found)})
        return found
    def list_sources(self) -> list[dict]: return self.vector_store.list_sources()
    def delete_source(self, source_id: str) -> bool: return self.vector_store.delete_source(source_id)
