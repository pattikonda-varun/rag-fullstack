# RAG Service — Hybrid Search over Internal Docs

Production-grade RAG pipeline: multi-format ingestion, 2 configurable chunking
strategies, hybrid dense+sparse retrieval with RRF fusion, LLM-as-judge
reranking, grounded generation with citation verification, composite
confidence scoring, and layered semantic caching — all open-source, built to
run on free-tier infrastructure (Render + Groq).

## Architecture

```
Documents (md/txt/html/pdf)
        │
        ▼
document_loader.py  →  chunker.py (fixed | recursive)
        │
        ▼
embedder.py (MiniLM, optionally int8-quantized) → dedup.py
        │
        ▼
vector_store.py (ChromaDB)  ⇄  bm25_index.py (rebuilt from Chroma, always in sync)


Query flow (pipeline.py):
  question
     │
     ▼
  cache.py [retrieval cache check] ──hit──▶ skip to generation cache check
     │ miss
     ▼
  retrieval.py: dense (Chroma) + sparse (BM25) → RRF fusion (top 10)
     │
     ▼
  reranker.py: batched Groq LLM-as-judge → top 5
     │
     ▼
  cache.py [generation cache check] ──hit──▶ return cached answer
     │ miss
     ▼
  generator.py: grounded answer + [n] citations (Groq)
     │
     ▼
  citation_verifier.py: does chunk n really support claim n? (LLM-as-judge)
     │
     ▼
  confidence_scorer.py: composite score (retrieval confidence + citation coverage)
     │
     ├─ low confidence → structured "I don't know" response
     └─ confident       → cache + return answer with citations + confidence
```

**Simplifications made for buildability** (worth knowing, and fine to
mention honestly if asked): chunking is fixed+recursive only (no semantic/
embedding-based chunking); confidence is 2 signals, not 3 (retrieval +
citation, no separate "completeness" LLM judge call); the cache has no
per-source staleness tracking — any re-ingestion just flushes the whole
cache; and cache keys aren't config-fingerprinted, so switching chunking
strategy between queries could technically serve a stale cache hit (fine
for a demo, worth flagging as a known limitation in an interview).

All metrics (cache hit ratio by layer, latency, confidence distribution,
citation pass rate, estimated cost saved) are exposed at `/metrics` for
Prometheus/Grafana.

## Setup

```bash
cd rag-service
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # add your GROQ_API_KEY (free at console.groq.com)
docker compose up -d   # starts local Redis
```

## Running

Sample internal docs are already in `data/raw/` (PTO, IT equipment, remote
work policies) so you can test end-to-end immediately.

```bash
cd src
uvicorn api:app --reload --port 8000
```

Then, in another terminal:

```bash
# Ingest the sample docs
curl -X POST http://localhost:8000/ingest -H "Content-Type: application/json" -d '{"strategy": "recursive"}'

# Ask a question
curl -X POST http://localhost:8000/query -H "Content-Type: application/json" \
  -d '{"question": "How many PTO days do I get?"}'

# Ask again — this time it should be a cache hit (near-instant)
curl -X POST http://localhost:8000/query -H "Content-Type: application/json" \
  -d '{"question": "How much paid time off do employees receive?"}'
```

That second question is worded differently but means the same thing — this
is what demonstrates the semantic cache actually working (compare response
times, or check `/metrics` for `rag_cache_requests_total`).

## Running the eval suite

```bash
python eval/eval_suite.py
```

Scores correctness, faithfulness, retrieval relevance, and citation accuracy
against `eval/golden_set.json`. Run this after any pipeline change (fixed vs
recursive chunking, different RRF weights, reranker on/off) to measure the
actual impact instead of eyeballing it.

## Fitting Render's free tier (512MB RAM)

By default the full-precision MiniLM model runs (~90MB). If you're tight on
memory in production:

```bash
python scripts/quantize_model.py    # run once, locally
```

This exports MiniLM to ONNX and quantizes it to int8 (~4x smaller). Then set
`USE_QUANTIZED_MODEL=true` in your production `.env`, and make sure the
`models/` folder is included in your deployment (see the commented line in
`Dockerfile`).

The reranker deliberately uses Groq (LLM-as-judge) instead of a local
cross-encoder model specifically to avoid loading a second model into
memory — this was a real tradeoff made for the free-tier constraint, not a
default choice.

## What's NOT in this service

Auth, RBAC enforcement (beyond accepting an `allowed_sources` filter),
document upload UI, rate limiting, and audit logging all live in the Spring
Boot layer, which calls this service over REST. This service is intentionally
a pure AI/retrieval component — see `/documents/upload`, `/query`, and
`/documents/{source}` (delete) as the three endpoints Spring Boot integrates
with.

## Next step

Spring Boot orchestration layer (auth, RBAC, document management, async
ingestion jobs) sits in front of this service — that's a separate project
folder, calling these same REST endpoints.
