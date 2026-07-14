"""API request/response schemas."""

from pydantic import BaseModel, Field


class ChatMessage(BaseModel):
    role: str  # "user" | "assistant"
    content: str


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=8000)
    history: list[ChatMessage] = Field(default_factory=list)


class Citation(BaseModel):
    index: int
    document_id: str
    filename: str
    page: int | None = None
    chunk_index: int
    score: float
    snippet: str


class DocumentSummary(BaseModel):
    document_id: str
    filename: str
    num_chunks: int
    uploaded_at: str | None = None


class HealthResponse(BaseModel):
    status: str  # "ok" | "degraded"
    llm_model: str
    embedding_model: str
    qdrant: str  # "up" | "down"
    document_count: int | None = None
    anthropic_configured: bool
