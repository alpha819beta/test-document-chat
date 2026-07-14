"""Retrieval: embed the query, search Qdrant, shape results for citations."""

from ..config import Settings
from .embeddings import Embedder
from .vectorstore import VectorStore

SNIPPET_CHARS = 240


def retrieve(
    query: str, embedder: Embedder, store: VectorStore, settings: Settings
) -> list[dict]:
    vector = embedder.embed_query(query)
    points = store.search(vector, settings.top_k, settings.min_score)

    results: list[dict] = []
    for i, point in enumerate(points):
        payload = point.payload or {}
        text = payload.get("text", "")
        results.append(
            {
                "index": i + 1,  # 1-based label used in the prompt and citations
                "document_id": payload.get("document_id", ""),
                "filename": payload.get("filename", "unknown"),
                "page": payload.get("page"),
                "chunk_index": payload.get("chunk_index", 0),
                "score": round(float(point.score), 4),
                "text": text,
                "snippet": text[:SNIPPET_CHARS].strip(),
            }
        )
    return results
