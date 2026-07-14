"""Document management: upload, list, delete."""

import asyncio
import os

from fastapi import APIRouter, File, HTTPException, UploadFile

from ..config import get_settings
from ..deps import get_embedder, get_store
from ..logging_config import get_logger
from ..models import DocumentSummary
from ..rag.ingest import ingest_document
from ..rag.parsing import UnsupportedFileType

router = APIRouter(tags=["documents"])
log = get_logger("documents")


@router.post("/documents", response_model=DocumentSummary)
async def upload_document(file: UploadFile = File(...)) -> DocumentSummary:
    settings = get_settings()
    filename = file.filename or "upload"
    ext = os.path.splitext(filename)[1].lower()

    if ext not in settings.allowed_extensions:
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported file type '{ext}'. Allowed: "
            + ", ".join(sorted(settings.allowed_extensions)),
        )

    data = await file.read()
    max_bytes = settings.max_upload_mb * 1024 * 1024
    if len(data) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds the {settings.max_upload_mb} MB limit.",
        )
    if not data:
        raise HTTPException(status_code=422, detail="Uploaded file is empty.")

    try:
        summary = await asyncio.to_thread(
            ingest_document, filename, data, get_embedder(), get_store(), settings
        )
    except (ValueError, UnsupportedFileType) as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception:
        log.exception("ingest_failed", filename=filename)
        raise HTTPException(status_code=500, detail="Failed to process document.")

    log.info(
        "document_ingested",
        filename=filename,
        document_id=summary.document_id,
        chunks=summary.num_chunks,
        size_bytes=len(data),
    )
    return summary


@router.get("/documents", response_model=list[DocumentSummary])
async def list_documents() -> list[DocumentSummary]:
    try:
        docs = await asyncio.to_thread(get_store().list_documents)
    except Exception:
        log.exception("list_documents_failed")
        raise HTTPException(status_code=503, detail="Vector store unavailable.")
    return [DocumentSummary(**d) for d in docs]


@router.delete("/documents/{document_id}")
async def delete_document(document_id: str) -> dict:
    try:
        await asyncio.to_thread(get_store().delete_document, document_id)
    except Exception:
        log.exception("delete_failed", document_id=document_id)
        raise HTTPException(status_code=503, detail="Vector store unavailable.")
    log.info("document_deleted", document_id=document_id)
    return {"status": "deleted", "document_id": document_id}
