"""Document loaders for uploaded files.

DOCX/PPTX are read with python-docx / python-pptx directly instead of
`unstructured` (CFG-06): same text output for our purposes, without hundreds of
MB of transitive dependencies and system libraries (libmagic, poppler, ...).
"""

from __future__ import annotations

import os
from pathlib import Path

from langchain_community.document_loaders import PyPDFLoader
from langchain_core.documents import Document

SUPPORTED_EXTENSIONS = {"pdf", "docx", "pptx", "txt"}

# Leading bytes ("magic numbers") for each binary type. DOCX/PPTX are zip files.
_SIGNATURES = {
    "pdf": (b"%PDF-",),
    "docx": (b"PK\x03\x04",),
    "pptx": (b"PK\x03\x04",),
}


def extension_of(filename: str) -> str:
    return filename.rsplit(".", 1)[-1].lower() if "." in filename else ""


def has_valid_signature(ext: str, head: bytes) -> bool:
    """Reject files whose content does not match their extension."""
    if ext == "txt":
        return b"\x00" not in head  # binary content masquerading as text
    signatures = _SIGNATURES.get(ext)
    return bool(signatures) and any(head.startswith(sig) for sig in signatures)


def _load_docx(path: str) -> list[Document]:
    import docx

    document = docx.Document(path)
    parts = [p.text for p in document.paragraphs if p.text.strip()]
    for table in document.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if cells:
                parts.append(" | ".join(cells))
    return [Document(page_content="\n".join(parts), metadata={"source": os.path.basename(path)})]


def _load_pptx(path: str) -> list[Document]:
    from pptx import Presentation

    docs = []
    for number, slide in enumerate(Presentation(path).slides, start=1):
        texts = []
        for shape in slide.shapes:
            if getattr(shape, "has_text_frame", False) and shape.text_frame.text.strip():
                texts.append(shape.text_frame.text)
        if texts:
            docs.append(
                Document(
                    page_content="\n".join(texts),
                    metadata={"source": os.path.basename(path), "page": number},
                )
            )
    return docs


class FileLoader:
    def __init__(self, file_path: str, display_name: str | None = None):
        self.file_path = file_path
        self.display_name = display_name or os.path.basename(file_path)

    def load(self) -> list[Document]:
        ext = extension_of(self.file_path)
        if ext == "txt":
            raw = Path(self.file_path).read_bytes()
            try:
                text = raw.decode("utf-8-sig")
            except UnicodeDecodeError:
                text = raw.decode("cp1252", errors="replace")
            docs = [Document(page_content=text)]
        elif ext == "pdf":
            docs = PyPDFLoader(self.file_path).load()
            for doc in docs:  # PyPDF pages are 0-based; show humans 1-based page numbers.
                if isinstance(doc.metadata.get("page"), int):
                    doc.metadata["page"] = doc.metadata["page"] + 1
        elif ext == "docx":
            docs = _load_docx(self.file_path)
        elif ext == "pptx":
            docs = _load_pptx(self.file_path)
        else:
            raise ValueError("Unsupported file type")
        for doc in docs:
            doc.metadata["source"] = self.display_name
        return [doc for doc in docs if doc.page_content.strip()]
