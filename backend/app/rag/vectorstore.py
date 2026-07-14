"""Qdrant vector store wrapper.

Encapsulates all Qdrant specifics behind a small interface. The collection is
created lazily on first use (so the app can start before Qdrant is ready) and
uses cosine distance to match the normalized bge embeddings.

Each chunk is one point; the payload carries provenance (document_id, filename,
page, chunk_index, text) used for retrieval, citations, and listing/deleting
documents.
"""

from datetime import datetime, timezone
from uuid import uuid4

from qdrant_client import QdrantClient, models

from .chunking import Chunk


class VectorStore:
    def __init__(
        self, url: str, collection: str, dim: int, timeout: int = 30
    ) -> None:
        # check_compatibility=False keeps construction fully local (no network
        # call on init), so the app starts fast and doesn't crash if Qdrant is
        # not up yet — the connection is made lazily on first real use.
        self._client = QdrantClient(
            url=url, timeout=timeout, check_compatibility=False
        )
        self._collection = collection
        self._dim = dim
        self._ensured = False

    def ensure_collection(self) -> None:
        if self._ensured:
            return
        existing = {c.name for c in self._client.get_collections().collections}
        if self._collection not in existing:
            self._client.create_collection(
                collection_name=self._collection,
                vectors_config=models.VectorParams(
                    size=self._dim, distance=models.Distance.COSINE
                ),
            )
        self._ensured = True

    def ping(self) -> bool:
        self._client.get_collections()
        return True

    def count(self) -> int:
        self.ensure_collection()
        return self._client.count(self._collection, exact=True).count

    def upsert_chunks(
        self,
        document_id: str,
        filename: str,
        chunks: list[Chunk],
        vectors: list[list[float]],
        uploaded_at: str | None = None,
    ) -> None:
        self.ensure_collection()
        uploaded_at = uploaded_at or datetime.now(timezone.utc).isoformat()
        points = [
            models.PointStruct(
                id=str(uuid4()),
                vector=vector,
                payload={
                    "document_id": document_id,
                    "filename": filename,
                    "chunk_index": chunk.chunk_index,
                    "page": chunk.page,
                    "text": chunk.text,
                    "uploaded_at": uploaded_at,
                },
            )
            for chunk, vector in zip(chunks, vectors)
        ]
        self._client.upsert(collection_name=self._collection, points=points)

    def search(
        self, vector: list[float], top_k: int, min_score: float
    ) -> list[models.ScoredPoint]:
        self.ensure_collection()
        result = self._client.query_points(
            collection_name=self._collection,
            query=vector,
            limit=top_k,
            with_payload=True,
            score_threshold=min_score if min_score > 0 else None,
        )
        return result.points

    def delete_document(self, document_id: str) -> None:
        self.ensure_collection()
        self._client.delete(
            collection_name=self._collection,
            points_selector=models.FilterSelector(
                filter=models.Filter(
                    must=[
                        models.FieldCondition(
                            key="document_id",
                            match=models.MatchValue(value=document_id),
                        )
                    ]
                )
            ),
        )

    def list_documents(self) -> list[dict]:
        """Aggregate points into per-document summaries.

        Scrolls the whole collection (fine at demo scale; for production this
        would move to a metadata table — see README).
        """
        self.ensure_collection()
        docs: dict[str, dict] = {}
        offset = None
        while True:
            points, offset = self._client.scroll(
                collection_name=self._collection,
                with_payload=True,
                with_vectors=False,
                limit=256,
                offset=offset,
            )
            for p in points:
                payload = p.payload or {}
                doc_id = payload.get("document_id")
                if not doc_id:
                    continue
                entry = docs.setdefault(
                    doc_id,
                    {
                        "document_id": doc_id,
                        "filename": payload.get("filename", "unknown"),
                        "num_chunks": 0,
                        "uploaded_at": payload.get("uploaded_at"),
                    },
                )
                entry["num_chunks"] += 1
            if offset is None:
                break
        return sorted(
            docs.values(), key=lambda d: d.get("uploaded_at") or "", reverse=True
        )
