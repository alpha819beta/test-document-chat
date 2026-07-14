# Chat With Your Docs

A retrieval-augmented (RAG) assistant: upload documents (PDF, TXT, Markdown, DOCX), then ask questions and get answers that are **grounded in the source text and cited back to it**. If the documents don't contain the answer, the assistant says so instead of guessing.

- **Backend:** Python + FastAPI, containerised. Local embeddings, Qdrant vector store, Claude for generation, SSE streaming.
- **Frontend:** Next.js (App Router) + TypeScript + Tailwind. Streaming chat, document management, inline citations.
- **One command to run**, one secret to provide (`ANTHROPIC_API_KEY`).

---

## Quick start

**Prerequisites:** Docker + Docker Compose, and an Anthropic API key.

```bash
# 1. Configure the one required secret
cp .env.example .env
#    then edit .env and set ANTHROPIC_API_KEY=sk-ant-...

# 2. Build and run everything
docker compose up --build
```

Then open:

| Service          | URL                              |
| ---------------- | -------------------------------- |
| **App (UI)**     | http://localhost:3000            |
| API docs         | http://localhost:8000/docs       |
| API health       | http://localhost:8000/api/health |
| Qdrant dashboard | http://localhost:6333/dashboard  |

Upload a document from the left sidebar, wait for it to be chunked and embedded, then ask a question. Answers stream in with a **Sources** panel underneath.

> First build takes a few minutes: the backend image downloads and bakes in the embedding model (~130 MB) so the container starts fast afterwards.

### Running the backend tests

```bash
cd backend
pip install -r requirements.txt
pytest
```

Tests cover the deterministic core (chunking boundary logic, parsing, prompt/message assembly) and the API surface (validation, health degradation). They don't require Qdrant or an API key to be running.

### Running without Docker (dev)

```bash
# Terminal 1 — Qdrant
docker run -p 6333:6333 qdrant/qdrant:v1.12.4

# Terminal 2 — backend
cd backend && pip install -r requirements.txt
QDRANT_URL=http://localhost:6333 uvicorn app.main:app --reload

# Terminal 3 — frontend
cd frontend && npm install && npm run dev
```

---

## Architecture

```mermaid
flowchart LR
    User([Browser]) -->|"chat / upload (SSE)"| FE[Next.js frontend]
    FE -->|"REST + SSE"| BE[FastAPI backend]

    subgraph Backend
        BE --> ING[Ingest: parse → chunk → embed]
        BE --> RET[Retrieve: embed query → search]
        BE --> GEN[Generate: prompt + stream]
    end

    ING --> EMB[[fastembed<br/>bge-small-en-v1.5]]
    RET --> EMB
    ING --> QD[(Qdrant<br/>vector store)]
    RET --> QD
    GEN --> CLAUDE[[Claude API]]
```

**Request lifecycle for a question:**

1. Frontend `POST /api/chat` with the message + prior turns.
2. Backend embeds the query and runs a top-k similarity search in Qdrant.
3. It streams a `sources` event immediately (UI shows citations right away).
4. If nothing relevant was retrieved, it streams a canned "I don't know" and stops — no LLM call.
5. Otherwise it builds a grounded prompt and streams Claude's answer token-by-token, then a `done` event with token usage.

**Ingestion lifecycle for an upload:** parse to page-aware segments → boundary-aware chunk → embed in a batch → upsert to Qdrant with provenance in each point's payload (`document_id`, `filename`, `page`, `chunk_index`, `text`).

### Repository layout

```
backend/
  app/
    main.py            # app wiring, CORS, request tracing
    config.py          # env-driven settings
    deps.py            # cached embedder + vector store singletons
    models.py          # Pydantic request/response schemas
    logging_config.py  # structlog setup
    rag/
      parsing.py       # file bytes -> page-aware Segments
      chunking.py      # boundary-aware sliding-window chunker
      embeddings.py    # fastembed wrapper (local, ONNX)
      vectorstore.py   # Qdrant client wrapper
      ingest.py        # parse -> chunk -> embed -> upsert
      retrieval.py     # embed query -> search -> shape results
      generation.py    # prompt construction + Anthropic client
    routers/           # health, documents, chat (SSE)
  tests/
frontend/
  app/                 # layout, page (state + streaming), globals
  components/          # Sidebar, ChatMessage, Composer
  lib/                 # api client (SSE parsing) + types
docker-compose.yml     # qdrant + backend + frontend
```

---

## RAG / LLM approach & decisions

This is the part I spent the most thought on. For each component I list what I considered and why I chose what I did.

### LLM (generation)

**Choice:** Claude via the Anthropic SDK, model configurable (`LLM_MODEL`), default `claude-opus-4-8`.

I used the streaming Messages API so tokens render as they arrive — for a chat product, perceived latency matters more than total latency. I deliberately kept the call minimal (model, system, messages, max_tokens) rather than reaching for thinking/effort knobs: for grounded extractive QA the model isn't doing hard multi-step reasoning, and extra thinking would only add latency. The model is env-configurable because the "right" model here is a cost/quality decision the operator should own — **for a high-volume version of this I'd actually run Sonnet or Haiku** and reserve Opus for hard analytical questions. I left the capable default in and made switching a one-line env change.

### Embedding model (retrieval)

**Choice:** `BAAI/bge-small-en-v1.5` (384-dim) running **locally** via `fastembed` (ONNX).

Considered: OpenAI/Voyage embedding APIs, larger local models (`bge-base`, `e5`), `sentence-transformers`.

The deciding factor was operational simplicity: a local embedding model means the entire stack needs **one** API key. bge-small is small, fast on CPU, and punches well above its size on retrieval benchmarks. I apply bge's recommended query instruction prefix to queries only (asymmetric retrieval) — a documented, free quality bump. The trade-off is that a hosted model like `voyage-3` would retrieve better; I judged the simplicity and zero-key setup worth it for this scope, and the model is a one-line swap if quality needs it.

### Vector database

**Choice:** Qdrant, as its own container.

Considered: Chroma (embedded), FAISS (in-process), pgvector (Postgres).

FAISS/Chroma-embedded are simpler for a demo but blur the "this is a real dependency you'd scale independently" story. Qdrant is production-grade, runs as a clean standalone service, has a good Python client and a dashboard for debugging, and persists to a volume. Using it as a separate service makes the deployment picture honest: the vector DB is a stateful component with its own scaling and backup concerns. I used cosine distance to match the normalised bge vectors.

### Orchestration framework

**Choice:** none — a thin, hand-written pipeline.

Considered: LangChain, LlamaIndex.

Those frameworks would have saved me some glue code, but for a system this size they add abstraction I'd then have to reverse-engineer to debug or customise. The whole RAG flow here is ~six small, readable modules (`parse → chunk → embed → store → retrieve → generate`) that anyone can follow top to bottom. I think that transparency is worth more than the framework's convenience at this scale, and it's the choice I'd defend in a code review. At larger scale I'd reconsider — LlamaIndex's ingestion connectors and query engines earn their keep once you have many source types and retrieval strategies.

### Chunking

**Choice:** a boundary-aware sliding window — fixed-size character windows with overlap, where each cut is snapped back to the nearest paragraph → line → sentence → word boundary so chunks don't end mid-sentence.

Character-based (not token-based) on purpose: it's deterministic, dependency-free, and fast at ingest. (~4 chars ≈ 1 token for English, so the defaults of 1200/200 are roughly 300/50 tokens.) Overlap preserves context that straddles a boundary. PDF chunks carry their **page number** so citations can point at a page. A token-aware splitter would pack the context window slightly better; I noted it as a future improvement rather than pulling in a tokenizer.

### Retrieval

Top-k (default 5) cosine search with a loose score floor (`MIN_SCORE`, default 0.2). The floor only drops obvious noise — I deliberately **did not** make it the primary "I don't know" mechanism, because an aggressive threshold produces frustrating false negatives. The real grounding guardrail is the prompt (below). If retrieval returns nothing above the floor, the backend short-circuits with a canned message and never calls the LLM.

### Prompt & context management

- **System prompt** enforces grounding: answer only from the provided excerpts, cite them by bracketed number, say "I don't know" when the answer isn't present, flag conflicting sources, and give the final answer only (no narrated reasoning).
- **Context** is assembled as labelled excerpts — `[1] (filename, p.3) …` — so the model can cite precisely and the UI can map each `[n]` back to its source card.
- **Conversation history** is included (capped to the last N turns) so follow-ups work, while the retrieved context is always for the *current* question.
- I chose **not** to force prompt caching. It only pays off with a large stable prefix, and here the volatile retrieved context dominates each request, so caching the small static system prompt wouldn't clear the minimum cacheable size. Honest call over a checkbox.

### Guardrails

1. **Grounding prompt** — the primary defence against hallucination; answer only from context, explicit "I don't know".
2. **Retrieval short-circuit** — no relevant chunks ⇒ no LLM call, canned response.
3. **Citations** — every answer is traceable to source snippets the user can expand and verify.
4. **Input validation** — file type/size limits, empty-file rejection, message length bounds.

### Quality controls

- Deterministic unit tests for the parts most likely to break silently (chunk coverage/size invariants, page provenance, message assembly, first-turn-must-be-user).
- Citations make answer quality **inspectable** by the user, which is the most valuable quality signal in a RAG product.
- Retrieval scores are logged per query so retrieval quality can be monitored.

### Observability

- **Structured JSON logs** (structlog) with a per-request `request_id` bound via contextvars and returned as `X-Request-ID`.
- Every request logs method/path/status/duration; ingestion logs chunk counts and sizes; each query logs hit count and **retrieval scores**; each generation logs the model and **token usage** (also surfaced in the UI per answer).
- `/api/health` reports Qdrant reachability, document count, configured model, and whether the API key is set — enough for a load balancer probe and a quick "is it wired up" check.

---

## What would be required to productionise this

The current build is a solid single-node demo. To run it for real on a hyperscaler (AWS as the example):

**Statelessness & scaling.** The backend is already stateless (all state lives in Qdrant), so it scales horizontally behind an ALB as an ECS/Fargate service or on EKS. The embedding model is CPU-bound; I'd right-size the task and autoscale on CPU/latency. The frontend is a static-ish Next.js app — deploy to its own service or a CDN.

**Vector store.** Move from the single Qdrant container to **Qdrant Cloud** or a replicated Qdrant cluster on EKS with persistent EBS volumes, snapshots, and backups. Add a real metadata store (Postgres/RDS) for the document registry instead of scrolling Qdrant to list documents — that scroll is fine at demo scale but O(points) and the first thing I'd replace.

**Async ingestion.** Right now upload → parse → embed → store is synchronous in the request. For large files or many uploads I'd push ingestion onto a queue (SQS + worker, or Celery) and report status via a job id, so the API stays responsive.

**Multi-tenancy & auth.** Add authentication (Cognito/JWT) and scope every Qdrant query by a tenant/user filter so users only retrieve their own documents. Today it's single-shared-space.

**Secrets & config.** `ANTHROPIC_API_KEY` moves to Secrets Manager / Parameter Store; no secrets in env files or images.

**Reliability & cost.** Retries/backoff and a circuit breaker around the Anthropic call; per-tenant rate limiting; a token-usage budget and alerting. Cache embeddings of identical chunks. Consider the Anthropic Batch API for bulk re-embedding jobs.

**Observability at scale.** Ship the JSON logs to CloudWatch/OpenSearch; add OpenTelemetry traces spanning retrieval + generation; dashboard retrieval scores, answer latency, token spend, and "I don't know" rate (a good proxy for retrieval coverage). Evaluation harness (below) wired into CI.

**Delivery.** The Dockerfiles are the deployment artifacts. I'd add CI (lint + tests + image build/scan/push to ECR) and IaC (Terraform) for the ALB/ECS/Qdrant/secrets. TLS at the edge; CORS locked to the real frontend origin.

---

## Key technical decisions (and why), in brief

- **Thin custom pipeline over a framework** — readability and debuggability at this scale (see above).
- **Local embeddings** — one API key for the whole system; easy swap if quality demands.
- **Qdrant as a separate service** — honest, production-shaped dependency.
- **SSE streaming end-to-end** — best perceived latency for chat; I parse the stream directly on the client rather than depending on `EventSource` (which is GET-only).
- **Frontend proxies `/api/*` to the backend (Next.js rewrites)** — the browser only ever talks to the origin it loaded from, so the app works from any device or host with no per-environment rebuild and no CORS. The Next server reaches the backend over the internal network via `BACKEND_INTERNAL_URL` (set to `http://backend:8000` in compose). This avoids the classic `NEXT_PUBLIC_*`-baked-`localhost` trap where the UI works on the host but not from other machines. Verified that multipart uploads and SSE both pass through the proxy unbuffered.
- **Lazy Qdrant connection + graceful health degradation** — the app starts and stays up even if Qdrant isn't ready yet, and says so, rather than crash-looping.
- **Provenance in every vector payload** — makes citations, page references, listing, and per-document deletion possible without a second datastore.

## Engineering standards I followed (and some I skipped)

**Followed:**

- Clear module boundaries; each RAG stage is one small, testable unit.
- Typed schemas (Pydantic on the backend, TypeScript throughout the frontend — SDK/API types, no redefined shapes).
- Config via environment, not hardcoded; one documented `.env`.
- Structured logging + request tracing from day one.
- Unit tests on the logic most likely to regress silently.
- Containerised, reproducible builds; non-root frontend runtime; slim images.
- Honest error handling — user-facing messages, full detail in logs.

**Skipped (deliberately, given the time box) — acknowledged, not hidden:**

- **No auth / multi-tenancy** — single shared document space.
- **No retrieval evaluation harness** — I reasoned about retrieval quality but didn't build a golden-question test set (the thing I'd add first with more time).
- **Synchronous ingestion** — fine for demo file sizes, would queue in production.
- **Document listing scrolls Qdrant** — O(points); a metadata table is the right fix.
- **No reranker / query rewriting** — single-shot dense retrieval only.
- **Thin frontend tests** — I invested UI time in UX over component tests.
- **Character-based chunking** — good enough; token-aware would pack context slightly better.

## How I used AI tools in this build

I used an AI coding assistant throughout, and my rule was: **it writes the code, I own the decisions.** Concretely —

- **Architecture and trade-offs were mine.** The choices in the RAG section (local embeddings, Qdrant, no framework, where the grounding guardrail lives) are decisions I made and can defend; I used the assistant to implement them well, not to make them.
- **I steered with tight specs** rather than vague prompts — "boundary-aware sliding-window chunker that snaps to paragraph/sentence, preserves page numbers, character-based" produces reviewable code; "write a chunker" produces something I'd have to redo.
- **I reviewed everything and pushed back** — e.g. I kept the LLM call minimal for latency, refused to force prompt caching where it wouldn't help, and kept the retrieval threshold loose so it wouldn't cause false "I don't know"s. Those are the kinds of judgment calls I don't outsource.
- **This README is my own thinking.** The assistant helped me phrase it; the reasoning, trade-offs, and "what I skipped" are honest and mine.

My **do's**: give it a clear spec and constraints, keep functions small so review is easy, make it explain non-obvious choices, and verify behaviour rather than trust it. My **don'ts**: let it choose the architecture, accept code I don't understand, or let it paper over a hard decision (auth, evaluation) with something that looks finished but isn't.

## What I'd do differently / add next, with more time

1. **A retrieval evaluation harness** — a set of golden Q→expected-source pairs, measuring hit rate / MRR, wired into CI. This is the single highest-value thing missing and would let me tune chunking/top-k/threshold with data instead of intuition.
2. **A reranker** (e.g. a cross-encoder or `bge-reranker`) over the top-k, plus **query rewriting** using chat history for better follow-up retrieval.
3. **Async, status-reported ingestion** with a job queue.
4. **Auth + per-user document scoping.**
5. **Token-aware chunking** and a metadata table for document management.
6. **Highlight which retrieved chunk each inline `[n]` maps to** and deep-link to the exact snippet.

## Screenshots

> _(Add screenshots / a short screen recording here.)_ Run `docker compose up --build`, open http://localhost:3000, upload a document, and ask a question — the streaming answer with its expandable **Sources** panel and per-answer token usage is the money shot.
