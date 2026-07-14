"""Ingestion pipeline: parse -> chunk -> embed -> upsert."""

from datetime import datetime, timezone
from uuid import uuid4

from ..config import Settings
from ..models import DocumentSummary
from .chunking import chunk_segments
from .embeddings import Embedder
from .parsing import parse_document
from .vectorstore import VectorStore


def ingest_document(
    filename: str,
    data: bytes,
    embedder: Embedder,
    store: VectorStore,
    settings: Settings,
) -> DocumentSummary:
    segments = parse_document(filename, data)
    if not segments:
        raise ValueError("No extractable text found in the document.")

    chunks = chunk_segments(segments, settings.chunk_size, settings.chunk_overlap)
    if not chunks:
        raise ValueError("Document produced no content after chunking.")

    vectors = embedder.embed_texts([c.text for c in chunks])

    document_id = str(uuid4())
    uploaded_at = datetime.now(timezone.utc).isoformat()
    store.upsert_chunks(document_id, filename, chunks, vectors, uploaded_at)

    return DocumentSummary(
        document_id=document_id,
        filename=filename,
        num_chunks=len(chunks),
        uploaded_at=uploaded_at,
    )
