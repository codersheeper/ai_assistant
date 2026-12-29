"""Safe file dispatch and parser registry."""
import csv
import hashlib
import json
import re
from pathlib import Path
from typing import Callable
from docx import Document
from pypdf import PdfReader
from .base import ParsedDocument

Parser = Callable[[Path], tuple[str, dict]]


class FileInput:
    ALLOWED = {".txt", ".md", ".pdf", ".docx", ".csv", ".json"}

    def __init__(self, max_bytes: int = 20 * 1024 * 1024) -> None:
        self.max_bytes = max_bytes
        self.parsers: dict[str, Parser] = {}
        for ext in (".txt", ".md"):
            self.register(ext, self.parse_plain_text)
        self.register(".pdf", self.parse_pdf)
        self.register(".docx", self.parse_docx)
        self.register(".csv", self.parse_csv)
        self.register(".json", self.parse_json)

    def register(self, extension: str, parser: Parser) -> None:
        self.parsers[extension.lower()] = parser

    def parse(self, path: Path) -> ParsedDocument:
        path = Path(path)
        ext = path.suffix.lower()
        if ext not in self.ALLOWED or ext not in self.parsers:
            raise ValueError(f"不支持的文件类型：{ext}")
        if not path.is_file() or path.stat().st_size > self.max_bytes:
            raise ValueError("文件不存在或超过大小上限")
        safe_name = re.sub(r"[^\w.\-\u4e00-\u9fff]", "_", path.name)
        raw = path.read_bytes()
        text, details = self.parsers[ext](path)
        if ext == ".pdf" and not text.strip():
            raise ValueError("PDF 未提取到文本；扫描件 OCR 暂不支持")
        return ParsedDocument(
            text=text,
            metadata={"file_name": safe_name, "file_hash": hashlib.sha256(raw).hexdigest(), **details},
        )

    @staticmethod
    def parse_plain_text(path: Path) -> tuple[str, dict]:
        return path.read_text(encoding="utf-8-sig"), {}

    @staticmethod
    def parse_pdf(path: Path) -> tuple[str, dict]:
        pages = PdfReader(str(path)).pages
        return "\n".join((page.extract_text() or "") for page in pages), {"pages": len(pages)}

    @staticmethod
    def parse_docx(path: Path) -> tuple[str, dict]:
        return "\n".join(paragraph.text for paragraph in Document(path).paragraphs), {}

    @staticmethod
    def parse_csv(path: Path) -> tuple[str, dict]:
        with path.open(encoding="utf-8-sig", newline="") as file:
            return "\n".join(",".join(row) for row in csv.reader(file)), {}

    @staticmethod
    def parse_json(path: Path) -> tuple[str, dict]:
        payload = json.loads(path.read_text(encoding="utf-8-sig"))
        return json.dumps(payload, ensure_ascii=False, indent=2), {}
