"""Chat endpoint with Server-Sent Events streaming.

Flow per request:
  1. Retrieve top-k chunks for the question.
  2. Emit a `sources` event so the UI can render citations immediately.
  3. If nothing relevant was found, stream a canned "I don't know" and stop
     (guardrail + saves tokens).
  4. Otherwise stream the grounded answer token-by-token, then a `done` event
     carrying token usage.

Event shape (one JSON object per SSE `data:` line):
  {"type": "sources", "sources": [...]}
  {"type": "delta",   "text": "..."}
  {"type": "done",    "usage": {...}, "model": "..."}
  {"type": "error",   "message": "..."}
"""

import asyncio
import json

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from ..config import get_settings
from ..deps import get_embedder, get_store
from ..logging_config import get_logger
from ..models import ChatRequest
from ..rag import generation
from ..rag.retrieval import retrieve

router = APIRouter(tags=["chat"])
log = get_logger("chat")


def _sse(payload: dict) -> str:
    return f"data: {json.dumps(payload)}\n\n"


def _citations(results: list[dict]) -> list[dict]:
    return [
        {
            "index": r["index"],
            "document_id": r["document_id"],
            "filename": r["filename"],
            "page": r["page"],
            "chunk_index": r["chunk_index"],
            "score": r["score"],
            "snippet": r["snippet"],
        }
        for r in results
    ]


@router.post("/chat")
async def chat(request: ChatRequest) -> StreamingResponse:
    settings = get_settings()

    async def event_stream():
        # --- Retrieval ---
        try:
            results = await asyncio.to_thread(
                retrieve, request.message, get_embedder(), get_store(), settings
            )
        except Exception:
            log.exception("retrieval_failed")
            yield _sse({"type": "error", "message": "Retrieval failed."})
            return

        yield _sse({"type": "sources", "sources": _citations(results)})
        log.info(
            "retrieval",
            question_chars=len(request.message),
            hits=len(results),
            scores=[r["score"] for r in results],
        )

        # --- Guardrail: no relevant context ---
        if not results:
            yield _sse({"type": "delta", "text": generation.NO_CONTEXT_MESSAGE})
            yield _sse({"type": "done", "usage": None, "model": None})
            return

        if not generation.anthropic_configured(settings):
            yield _sse(
                {
                    "type": "error",
                    "message": "ANTHROPIC_API_KEY is not configured on the server.",
                }
            )
            return

        # --- Generation ---
        context = generation.build_context(results)
        messages = generation.build_messages(
            request.history, context, request.message, settings.max_history_messages
        )
        client = generation.get_client(settings.anthropic_api_key)

        try:
            async with client.messages.stream(
                model=settings.llm_model,
                max_tokens=settings.llm_max_tokens,
                system=generation.SYSTEM_PROMPT,
                messages=messages,
            ) as stream:
                async for text in stream.text_stream:
                    yield _sse({"type": "delta", "text": text})
                final = await stream.get_final_message()

            usage = {
                "input_tokens": final.usage.input_tokens,
                "output_tokens": final.usage.output_tokens,
            }
            log.info("generation", model=final.model, **usage)
            yield _sse({"type": "done", "usage": usage, "model": final.model})
        except Exception as e:
            log.exception("generation_failed")
            yield _sse(
                {
                    "type": "error",
                    "message": f"Generation failed: {type(e).__name__}. "
                    "Check the API key and server logs.",
                }
            )

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
