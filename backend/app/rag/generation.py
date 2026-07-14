"""Generation: prompt construction and the Anthropic client.

Prompt-engineering choices (see README for the full rationale):
- System prompt enforces grounding: answer only from CONTEXT, say "I don't
  know" otherwise, cite excerpts by bracketed number. This is the primary
  hallucination guardrail.
- Context is labelled [1], [2], ... with filename/page so the model can cite
  precisely and the UI can map citations back to sources.
- Concise-answer / no-visible-reasoning instruction keeps latency down and
  prevents scratchpad leakage when thinking is off.
"""

import os
from functools import lru_cache

from anthropic import AsyncAnthropic

from ..config import Settings
from ..models import ChatMessage

SYSTEM_PROMPT = """You are a precise assistant that answers questions strictly \
from the provided document excerpts.

Rules:
- Answer ONLY using information in the CONTEXT below. Do not rely on outside or \
prior knowledge.
- If the answer is not contained in the context, say you don't know based on \
the uploaded documents. Never fabricate facts, figures, or citations.
- Cite the excerpts you used with bracketed numbers matching their labels, e.g. \
[1], [2]. Place citations next to the claims they support.
- If excerpts disagree, point out the discrepancy rather than picking one \
silently.
- Be concise and direct. Give the final answer only — do not restate the \
question or narrate your reasoning."""

NO_CONTEXT_MESSAGE = (
    "I couldn't find anything relevant to that in your uploaded documents. "
    "Try rephrasing the question, or upload a document that covers this topic."
)


def build_context(results: list[dict]) -> str:
    parts: list[str] = []
    for r in results:
        location = r["filename"]
        if r.get("page"):
            location += f", p.{r['page']}"
        parts.append(f"[{r['index']}] ({location})\n{r['text']}")
    return "\n\n".join(parts)


def build_messages(
    history: list[ChatMessage],
    context: str,
    question: str,
    max_history: int,
) -> list[dict]:
    messages: list[dict] = []
    for m in history[-max_history:]:
        role = m.role if m.role in ("user", "assistant") else "user"
        messages.append({"role": role, "content": m.content})

    # The Anthropic API requires the first message to be from the user.
    while messages and messages[0]["role"] != "user":
        messages.pop(0)

    messages.append(
        {"role": "user", "content": f"CONTEXT:\n{context}\n\nQUESTION: {question}"}
    )
    return messages


def anthropic_configured(settings: Settings) -> bool:
    return bool(settings.anthropic_api_key or os.getenv("ANTHROPIC_API_KEY"))


@lru_cache
def get_client(api_key: str) -> AsyncAnthropic:
    # api_key is the cache key so a config change yields a fresh client.
    return AsyncAnthropic(api_key=api_key or None)
