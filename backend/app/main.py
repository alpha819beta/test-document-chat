"""FastAPI application entrypoint.

Wires up logging, CORS, per-request tracing, and the API routers. Startup does
no network work (Qdrant is contacted lazily), so the process comes up fast and
stays up even if Qdrant isn't ready yet — health reports that state instead.
"""

import time
import uuid

import structlog
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from .config import get_settings
from .logging_config import configure_logging, get_logger
from .routers import chat, documents, health

configure_logging()
settings = get_settings()
log = get_logger("app")

app = FastAPI(title="Chat With Your Docs API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_context(request: Request, call_next):
    request_id = uuid.uuid4().hex[:8]
    structlog.contextvars.clear_contextvars()
    structlog.contextvars.bind_contextvars(
        request_id=request_id, method=request.method, path=request.url.path
    )
    start = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        log.exception("unhandled_error")
        raise
    duration_ms = round((time.perf_counter() - start) * 1000, 1)
    log.info("request", status=response.status_code, duration_ms=duration_ms)
    response.headers["X-Request-ID"] = request_id
    return response


app.include_router(health.router, prefix="/api")
app.include_router(documents.router, prefix="/api")
app.include_router(chat.router, prefix="/api")


@app.get("/")
async def root() -> dict:
    return {"service": "chat-with-your-docs", "docs": "/docs", "health": "/api/health"}
