# Chat With Your Docs

A RAG assistant: upload documents (PDF, TXT, Markdown, DOCX), ask questions, and get answers grounded in the source text with citations. If the answer isn't in the documents, it says so instead of guessing.

## Stack

| Layer      | Choice                                             |
| ---------- | -------------------------------------------------- |
| Frontend   | Next.js (App Router) + TypeScript + Tailwind       |
| Backend    | FastAPI (Python), streaming responses (SSE)        |
| Embeddings | `fastembed` — `bge-small-en-v1.5`, runs locally    |
| Vector DB  | Qdrant                                             |
| LLM        | Claude (Anthropic API)                             |
| Runtime    | Docker Compose (qdrant + backend + frontend)       |

## Quick start

Requires Docker + an Anthropic API key.

```bash
cp .env.example .env          # set ANTHROPIC_API_KEY
docker compose up --build
```

| Service    | URL                              |
| ---------- | -------------------------------- |
| App        | http://localhost:3000            |
| API docs   | http://localhost:8000/docs       |
| Health     | http://localhost:8000/api/health |
| Qdrant UI  | http://localhost:6333/dashboard  |

Open the app, upload a document from the sidebar, then ask a question.

> First build takes a few minutes — the backend image bakes in the embedding model so startup is fast afterwards.

Accessing from another device on the network: open `http://<host-ip>:3000`. The browser only talks to the frontend; the frontend proxies API calls to the backend internally, so no extra config is needed.

## Architecture

```mermaid
flowchart LR
    U([Browser]) -->|/api/* same-origin| FE[Next.js]
    FE -->|proxy to backend:8000| BE[FastAPI]
    BE --> EMB[[fastembed]]
    BE --> QD[(Qdrant)]
    BE --> LLM[[Claude API]]
```

**Ask a question:** embed query → similarity search in Qdrant → build a grounded prompt from the top matches → stream Claude's answer + citations. If nothing relevant is found, the backend returns an "I don't know" without calling the LLM.

**Upload a document:** parse (page-aware) → chunk (boundary-aware, with overlap) → embed → store in Qdrant with source metadata (filename, page, chunk index).

The frontend talks only to its own origin; Next.js proxies `/api/*` to the backend over the internal network. This keeps it working from any device and removes CORS from the picture.

## Project structure

```
backend/
  app/
    main.py            # app wiring, CORS, request logging
    config.py          # env-driven settings
    models.py          # request/response schemas
    rag/               # parsing, chunking, embeddings, vectorstore,
                       #   ingest, retrieval, generation
    routers/           # health, documents, chat (SSE)
  tests/
frontend/
  app/                 # layout + page (chat state, streaming)
  components/          # Sidebar, ChatMessage, Composer
  lib/                 # API client + types
docker-compose.yml
```

## Configuration

All optional except the key. See `.env.example`.

| Variable            | Default            | Purpose                          |
| ------------------- | ------------------ | -------------------------------- |
| `ANTHROPIC_API_KEY` | —                  | **Required.** Only secret needed |
| `LLM_MODEL`         | `claude-opus-4-8`  | Generation model                 |
| `TOP_K`             | `5`                | Chunks retrieved per query       |
| `CHUNK_SIZE`        | `1200`             | Chunk size (characters)          |
| `CHUNK_OVERLAP`     | `200`              | Overlap between chunks           |
| `MIN_SCORE`         | `0.2`              | Similarity floor for retrieval   |
| `MAX_UPLOAD_MB`     | `25`               | Upload size limit                |

## Tests

```bash
cd backend
pip install -r requirements.txt
pytest
```

Cover chunking, parsing, prompt assembly, and API validation.

## Design decisions & trade-offs

Short notes on the main choices (expand with your own reasoning):

- **Local embeddings** so the whole stack needs one API key; easy to swap for a hosted model if retrieval quality needs it.
- **Qdrant as its own service** rather than an embedded store — closer to a real deployment and scales independently.
- **No RAG framework (LangChain/LlamaIndex)** — the pipeline is small enough to read top-to-bottom, which matters more than the convenience at this scale.
- **Grounding guardrail** lives in the prompt (answer only from context, cite sources, say "I don't know"); the retrieval score floor is loose on purpose to avoid false "not found" answers.
- **Character-based chunking** with boundary snapping — deterministic and dependency-free; token-aware would pack context slightly better.
- **SSE streaming** for responsiveness; frontend proxies `/api/*` so it works from any device.

## Known limitations / next steps

- No auth or multi-tenancy (single shared document space).
- Synchronous ingestion — would move to a background queue for large files.
- Document listing scrolls Qdrant — a metadata table would scale better.
- No reranker or query rewriting yet.
- Retrieval quality isn't measured — a golden-question evaluation set is the first thing to add.
