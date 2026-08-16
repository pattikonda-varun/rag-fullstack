"""
api.py
------
REST API exposing the RAG pipeline. Spring Boot calls this as a backend
service — it never touches embeddings/retrieval/generation logic directly,
just these endpoints.

Run with:
    uvicorn api:app --host 0.0.0.0 --port 8000
"""

from fastapi import FastAPI, UploadFile, File
from pydantic import BaseModel
from prometheus_client import generate_latest, CONTENT_TYPE_LATEST
from fastapi.responses import Response
import os
import shutil

from pipeline import RAGPipeline
from config import RAW_DIR, DEFAULT_CHUNKING_STRATEGY

app = FastAPI(title="RAG Service", version="1.0")
pipeline = RAGPipeline()


class QueryRequest(BaseModel):
    question: str
    allowed_sources: list[str] | None = None   # RBAC filter, populated by Spring Boot
    strategy: str = DEFAULT_CHUNKING_STRATEGY


class IngestRequest(BaseModel):
    strategy: str = DEFAULT_CHUNKING_STRATEGY


@app.post("/query")
def query_endpoint(req: QueryRequest):
    return pipeline.query(req.question, allowed_sources=req.allowed_sources, strategy=req.strategy)


@app.post("/documents/upload")
async def upload_document(file: UploadFile = File(...)):
    """Spring Boot's upload endpoint calls this after storing its own metadata row.
    Saves the raw file, then triggers ingestion for just that file."""
    os.makedirs(RAW_DIR, exist_ok=True)
    dest_path = os.path.join(RAW_DIR, file.filename)
    with open(dest_path, "wb") as f:
        shutil.copyfileobj(file.file, f)

    result = pipeline.reindex_source(dest_path)
    return result


@app.delete("/documents/{source}")
def delete_document(source: str):
    pipeline.vector_store.delete_by_source(source)
    all_chunks = pipeline.vector_store.get_all_chunks()
    pipeline.bm25_index.build(all_chunks)
    pipeline.bm25_index.save()
    pipeline.cache.clear_all()  # documents changed -> cache may be stale, simplest fix is a full flush
    return {"status": "ok", "source": source}


@app.post("/ingest")
def ingest_endpoint(req: IngestRequest):
    """Bulk ingest everything currently in data/raw/. Used for initial setup/demo seeding."""
    return pipeline.ingest(strategy=req.strategy)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
