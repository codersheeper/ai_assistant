"""Chinese-aware recursive text splitting."""
from langchain_text_splitters import RecursiveCharacterTextSplitter
from .base import Chunk


def split_document(text: str, metadata: dict, size: int = 600, overlap: int = 100) -> list[Chunk]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=size,
        chunk_overlap=overlap,
        separators=["\n# ", "\n\n", "\n", "。", "！", "？", "；", "，", " ", ""],
    )
    return [
        Chunk(text=part, metadata={**metadata, "chunk_index": index})
        for index, part in enumerate(splitter.split_text(text))
    ]
