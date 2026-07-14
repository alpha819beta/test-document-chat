"""Document parsing.

Turns an uploaded file into a list of `Segment`s. A segment is a contiguous
piece of source text with an optional page number, so citations can point back
to a page (for PDFs). Chunking (see `chunking.py`) then splits segments while
preserving that provenance.
"""

import io
import os
from dataclasses import dataclass


@dataclass
class Segment:
    text: str
    page: int | None = None


class UnsupportedFileType(ValueError):
    pass


def _parse_pdf(data: bytes) -> list[Segment]:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    segments: list[Segment] = []
    for i, page in enumerate(reader.pages):
        text = (page.extract_text() or "").strip()
        if text:
            segments.append(Segment(text=text, page=i + 1))
    return segments


def _parse_docx(data: bytes) -> list[Segment]:
    from docx import Document

    doc = Document(io.BytesIO(data))
    text = "\n".join(p.text for p in doc.paragraphs if p.text.strip())
    return [Segment(text=text)] if text.strip() else []


def _parse_text(data: bytes) -> list[Segment]:
    text = data.decode("utf-8", errors="replace").strip()
    return [Segment(text=text)] if text else []


def parse_document(filename: str, data: bytes) -> list[Segment]:
    """Parse `data` into text segments based on the file extension."""
    ext = os.path.splitext(filename)[1].lower()
    if ext == ".pdf":
        return _parse_pdf(data)
    if ext == ".docx":
        return _parse_docx(data)
    if ext in {".txt", ".md", ".markdown"}:
        return _parse_text(data)
    raise UnsupportedFileType(f"Unsupported file type: {ext or '(none)'}")
