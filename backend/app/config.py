"""Application configuration.

All settings are overridable via environment variables (see `.env.example`).
In Docker they are injected by docker-compose; locally they can live in a `.env`
file in the process working directory.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    # --- LLM (generation) ---
    anthropic_api_key: str = ""
    llm_model: str = "claude-opus-4-8"
    llm_max_tokens: int = 4096
    # Number of prior chat turns to include for follow-up context.
    max_history_messages: int = 6

    # --- Embeddings (retrieval) ---
    # Runs locally via fastembed (ONNX). Keeps the stack to a single API key.
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    embedding_dim: int = 384
    embedding_cache_dir: str = "/app/.cache/fastembed"
    # bge-v1.5 retrieval instruction applied to queries only (asymmetric search).
    query_prefix: str = "Represent this sentence for searching relevant passages: "

    # --- Vector store ---
    qdrant_url: str = "http://localhost:6333"
    qdrant_collection: str = "documents"
    qdrant_timeout: int = 30

    # --- Chunking (character-based; ~4 chars ≈ 1 token) ---
    chunk_size: int = 1200
    chunk_overlap: int = 200

    # --- Retrieval ---
    top_k: int = 5
    # Cosine-similarity floor. Loose by design — the prompt is the primary
    # "I don't know" guardrail; this just drops obvious noise.
    min_score: float = 0.2

    # --- Uploads ---
    max_upload_mb: int = 25

    # --- CORS ---
    cors_origins: str = "http://0.0.0.0:3000"

    # --- Logging ---
    log_level: str = "INFO"
    log_json: bool = True

    # Allowed upload extensions (not env-driven).
    allowed_extensions: frozenset[str] = frozenset(
        {".pdf", ".txt", ".md", ".markdown", ".docx"}
    )

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
