# RAG Orchestrator — Full Stack

A production-style RAG (Retrieval-Augmented Generation) system split across
three independently-built services, unified here into one repo for local
demo purposes: run the whole thing with a single command.

```
┌─────────────────┐      ┌──────────────────────┐      ┌─────────────────────┐
│  React Frontend   │─────▶│  Spring Boot Layer    │─────▶│  Python RAG Service   │
│  (login, upload,  │      │  (auth, RBAC, async   │      │  (chunking, hybrid    │
│   chat + confidence)     │   ingestion, audit log) │     │   retrieval, LLM gen) │
└─────────────────┘      └──────────┬───────────┘      └───────────┬─────────┘
                                     │                                │
                              ┌──────▼──────┐                  ┌──────▼──────┐
                              │  PostgreSQL   │                  │    Redis      │
                              │  (users, docs, │                  │  (semantic    │
                              │   query logs)  │                  │   cache)      │
                              └─────────────┘                  └─────────────┘
```

## What each service owns

| Service | Responsibility |
|---|---|
| **rag-frontend** (React) | Login/register UI, document upload with live status, chat interface with confidence visualization |
| **rag-orchestrator** (Spring Boot) | JWT auth, role-based access control (ADMIN/EMPLOYEE/VIEWER), document metadata, async ingestion jobs, query audit logging |
| **rag-service** (Python/FastAPI) | Multi-format document parsing, hybrid dense+sparse retrieval with RRF fusion, LLM-as-judge reranking, grounded generation with citation verification, confidence scoring, semantic caching |

Access control is enforced at the **retrieval layer**, not as an afterthought:
Spring Boot resolves which documents a user's role can see and passes only
those filenames to the Python service, which filters *during* the vector
search itself — a `VIEWER` querying an `INTERNAL` document never retrieves
so much as a chunk of it.

## Project structure

```
rag-fullstack/
├── docker-compose.yml       ← the one file that runs everything
├── .env.example              ← copy to .env, fill in 2 values
├── README.md                  (this file)
│
├── rag-service/                Python RAG pipeline
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── src/
│   │   ├── api.py                FastAPI endpoints
│   │   ├── pipeline.py            orchestrates ingest + query
│   │   ├── document_loader.py     md/txt/html/pdf parsing
│   │   ├── chunker.py             fixed + recursive strategies
│   │   ├── embedder.py            local sentence-transformers model
│   │   ├── dedup.py               near-duplicate filtering
│   │   ├── vector_store.py        ChromaDB
│   │   ├── bm25_index.py          sparse keyword search
│   │   ├── retrieval.py           RRF fusion
│   │   ├── reranker.py            Groq LLM-as-judge
│   │   ├── generator.py           grounded answer + citations
│   │   ├── citation_verifier.py   checks citations actually hold up
│   │   ├── confidence_scorer.py   composite confidence score
│   │   ├── cache.py               semantic caching (retrieval + generation layers)
│   │   └── metrics.py             Prometheus metrics
│   ├── eval/                       golden-set evaluation suite
│   └── data/raw/                    sample documents, seeded at build time
│
├── rag-orchestrator/            Spring Boot orchestration layer
│   ├── Dockerfile
│   ├── pom.xml
│   └── src/main/java/com/varun/ragorchestrator/
│       ├── config/                  security, async, CORS, Swagger, WebClient
│       ├── entity/                   User, Document, QueryLog + enums
│       ├── repository/                Spring Data JPA repositories
│       ├── security/                  JWT generation/validation/filter
│       ├── dto/                        request/response objects
│       ├── service/                    business logic (auth, documents, query, RAG client)
│       └── controller/                 REST endpoints
│
└── rag-frontend/                 React frontend
    ├── Dockerfile
    ├── package.json
    └── src/
        ├── App.jsx                  screen switching, auth state, toasts
        ├── api.js                    every backend call, in one place
        ├── styles.css                 all styling
        └── components/
            ├── Login.jsx
            ├── Documents.jsx           upload + live status polling
            ├── Chat.jsx                 query + elapsed time + confidence
            ├── ConfidenceBadge.jsx       confidence gauge + sub-score bars
            └── Toast.jsx                  transient action feedback
```

## Prerequisites

- Docker + Docker Compose (Docker Desktop covers both)
- A free Groq API key: https://console.groq.com

That's it — no Java, no Node, no Python installed on your machine required;
Docker builds everything inside containers.

## Running it — one command

```bash
git clone <this-repo>
cd rag-fullstack
cp .env.example .env
```

Open `.env` and fill in:
```
GROQ_API_KEY=<your real key>
JWT_SECRET=<any long random string>
```
Generate a random JWT secret if you don't have one handy:
```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Then:
```bash
docker compose up --build
```

First run takes a few minutes — it's building 3 Docker images and
downloading the embedding model inside the Python container. Subsequent
runs are much faster (Docker caches layers, and the Postgres/Chroma data
persists in named volumes).

**When it's ready:**
- Frontend: http://localhost:5173
- Spring Boot Swagger docs: http://localhost:8080/swagger-ui.html
- Python service docs: http://localhost:8000/docs

## Trying it out

1. Open http://localhost:5173, register an account (pick role `ADMIN`)
2. Upload a document — access level `INTERNAL`. Watch its status move
   `PENDING` → `PROCESSING` → `INDEXED` live (no manual refresh needed)
3. Switch to the Chat tab, ask a question about it — you'll get a grounded
   answer with inline citations, a confidence score, and the elapsed
   response time
4. **The best demo moment:** register a second account with role
   `VIEWER`, log in as them, and ask the same question. You should get a
   low-confidence "not enough information" response — the `VIEWER` never
   even retrieves chunks from the `INTERNAL` document, because Spring
   Boot's RBAC filtering happens before the Python service's vector
   search runs, not after.

## Stopping / resetting

```bash
docker compose down          # stops everything, keeps your data
docker compose down -v       # stops everything AND wipes Postgres/Chroma data — full reset
```

## Design decisions worth being able to explain

- **Local embeddings, not an embedding API.** Originally explored Google's
  Gemini embedding API to reduce memory footprint for a cloud free-tier
  deployment, but its free-tier rate limits (100 requests/minute, with
  each individual text chunk counting as one request) proved too fragile
  for reliable use — even a single-page PDF could trip it. Once running
  via docker-compose on a normal machine instead of a memory-constrained
  cloud tier, a local model is simply more reliable: no quota, no network
  dependency, no surprises mid-demo.
- **Async document ingestion via Spring's `@Async`, not Kafka/RabbitMQ.**
  Deliberate simplification — gets the same non-blocking upload UX without
  adding a message broker as a fourth service to run and explain.
- **Hybrid retrieval (dense + sparse + RRF), not dense-only.** Catches
  exact keyword matches (function names, config keys, error codes) that
  pure semantic search can miss.
- **LLM-as-judge reranking via Groq, not a local cross-encoder model.**
  Avoids loading a second ML model into memory; batched into a single
  prompt (top-10 → top-5) to keep added latency low.
- **Layered semantic caching**, checked before both retrieval and
  generation — a semantically similar question (different wording, same
  meaning) can skip expensive work entirely.
- **RBAC enforced at the retrieval layer.** Spring Boot resolves allowed
  document filenames by role and passes only those to the Python service,
  which filters *during* the vector search — not a post-hoc check on the
  final answer.

## Known limitations (honest, not hidden)

- No rate limiting or streaming responses in Spring Boot — scoped out
  early as natural "next project" additions rather than scope creep here.
- The cache has no per-document staleness tracking — re-ingesting any
  document flushes the entire cache rather than just affected entries.
- Confidence scoring uses 2 signals (retrieval confidence + citation
  coverage), not 3 — a "completeness" LLM-judge signal was cut to keep
  the system buildable and explainable end to end.
- This repo is optimized for local docker-compose demo, not cloud
  deployment — env var names and a few defaults would need adjusting to
  deploy the three services to Render/Vercel/etc. individually.
