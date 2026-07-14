"""Shared singletons.

The embedder loads a model into memory and the vector store holds a connection,
so both are cached process-wide. The embedder is created lazily on first use
(document upload or chat) rather than at import, keeping startup fast.
"""

from functools import lru_cache

from .config import get_settings
from .rag.embeddings import Embedder
from .rag.vectorstore import VectorStore


@lru_cache
def get_embedder() -> Embedder:
    s = get_settings()
    return Embedder(s.embedding_model, s.embedding_cache_dir, s.query_prefix)


@lru_cache
def get_store() -> VectorStore:
    s = get_settings()
    return VectorStore(
        url=s.qdrant_url,
        collection=s.qdrant_collection,
        dim=s.embedding_dim,
        timeout=s.qdrant_timeout,
    )
