"""Replaceable Chroma local vector store adapter."""
from pathlib import Path
from langchain_chroma import Chroma
from langchain_core.documents import Document
from .base import Chunk


class LocalVectorStore:
    def __init__(self, embeddings, path: Path) -> None:
        self.store = Chroma(
            collection_name="radar_knowledge",
            embedding_function=embeddings,
            persist_directory=str(path),
        )

    def replace_source(self, source_id: str, chunks: list[Chunk]) -> None:
        self.store.delete(where={"source_id": source_id})
        if chunks:
            self.store.add_documents(
                [Document(page_content=chunk.text, metadata=chunk.metadata) for chunk in chunks],
                ids=[f"{source_id}:{chunk.metadata['chunk_index']}" for chunk in chunks],
            )

    def search(self, query: str, top_k: int) -> list[Chunk]:
        return [
            Chunk(text=document.page_content, metadata=document.metadata)
            for document, _ in self.store.similarity_search_with_score(query, k=top_k)
        ]

    def list_sources(self) -> list[dict]:
        rows = self.store.get(include=["metadatas"])["metadatas"]
        unique = {
            metadata["source_id"]: {
                "source_id": metadata["source_id"],
                "file_name": metadata["file_name"],
                "file_hash": metadata["file_hash"],
            }
            for metadata in rows
        }
        return list(unique.values())

    def delete_source(self, source_id: str) -> bool:
        before = len(self.store.get(where={"source_id": source_id})["ids"])
        self.store.delete(where={"source_id": source_id})
        return before > 0
