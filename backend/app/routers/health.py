"""Health / readiness endpoint."""

import asyncio

from fastapi import APIRouter

from ..config import get_settings
from ..deps import get_store
from ..models import HealthResponse
from ..rag.generation import anthropic_configured

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    settings = get_settings()
    store = get_store()

    qdrant_status = "up"
    doc_count: int | None = None
    try:
        doc_count = await asyncio.to_thread(store.count)
    except Exception:
        qdrant_status = "down"

    return HealthResponse(
        status="ok" if qdrant_status == "up" else "degraded",
        llm_model=settings.llm_model,
        embedding_model=settings.embedding_model,
        qdrant=qdrant_status,
        document_count=doc_count,
        anthropic_configured=anthropic_configured(settings),
    )
