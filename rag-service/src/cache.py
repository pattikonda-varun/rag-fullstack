"""
cache.py
--------
Layered semantic caching, embedded directly in the pipeline (no separate
service).

Two cache layers, checked at two different points in pipeline.py:

  1. RETRIEVAL cache — keyed by semantic similarity of the query alone.
     A hit skips dense+sparse+RRF+rerank entirely and reuses the cached
     chunk list.

  2. GENERATION cache — stricter: keyed by semantic similarity of the query
     AND a hash of the retrieved chunk IDs (the "context signature"). A hit
     here skips the LLM call entirely. Because it's tied to the exact
     context, a stale/wrong cached answer can't be served just because the
     wording of a question was similar — the underlying evidence must
     match too.


"""

import hashlib
import json
import numpy as np
import redis

from config import (
    REDIS_URL, SEMANTIC_CACHE_SIMILARITY_THRESHOLD,
    RETRIEVAL_CACHE_TTL_SECONDS, GENERATION_CACHE_TTL_SECONDS,
)


def _context_signature(chunk_ids: list[str]) -> str:
    """Hash of the sorted chunk IDs used to generate an answer — the
    'evidence fingerprint' the generation cache is keyed against."""
    serialized = json.dumps(sorted(chunk_ids))
    return hashlib.sha256(serialized.encode()).hexdigest()[:16]


class SemanticCache:
    def __init__(self, embedder):
        self.redis = redis.from_url(REDIS_URL, decode_responses=True)
        self.embedder = embedder

    # ------------------------------------------------------------------
    # Internal: semantic lookup against a given cache "bucket"
    # ------------------------------------------------------------------
    def _find_semantic_match(self, bucket: str, query_embedding: np.ndarray,
                              threshold: float = SEMANTIC_CACHE_SIMILARITY_THRESHOLD) -> str | None:
        """
        Scans cached query embeddings in `bucket` (a redis hash: entry_key -> embedding json)
        and returns the entry_key of the closest match above threshold, or None.

        NOTE: this is a linear scan, which is fine for a demo-scale cache
        (hundreds to low-thousands of cached queries). At real production
        scale you'd swap this for a small ANN index — worth mentioning as a
        known scaling limitation.
        """
        embeddings_key = f"{bucket}:embeddings"
        all_entries = self.redis.hgetall(embeddings_key)
        if not all_entries:
            return None

        best_key, best_sim = None, -1.0
        for entry_key, emb_json in all_entries.items():
            cached_emb = np.array(json.loads(emb_json))
            sim = float(np.dot(query_embedding, cached_emb))  # both normalized -> cosine sim
            if sim > best_sim:
                best_sim, best_key = sim, entry_key

        return best_key if best_sim >= threshold else None

    def _store_embedding(self, bucket: str, entry_key: str, query_embedding: np.ndarray) -> None:
        self.redis.hset(f"{bucket}:embeddings", entry_key, json.dumps(query_embedding.tolist()))

    # ------------------------------------------------------------------
    # Retrieval-layer cache
    # ------------------------------------------------------------------
    def get_retrieval(self, query: str, query_embedding: np.ndarray) -> list[dict] | None:
        bucket = "retrieval"
        match_key = self._find_semantic_match(bucket, query_embedding)
        if match_key is None:
            return None
        cached = self.redis.get(f"{bucket}:data:{match_key}")
        return json.loads(cached) if cached else None

    def set_retrieval(self, query: str, query_embedding: np.ndarray, chunks: list[dict]) -> None:
        bucket = "retrieval"
        entry_key = hashlib.sha256(query.encode()).hexdigest()[:16]
        self._store_embedding(bucket, entry_key, query_embedding)
        self.redis.set(f"{bucket}:data:{entry_key}", json.dumps(chunks), ex=RETRIEVAL_CACHE_TTL_SECONDS)

    # ------------------------------------------------------------------
    # Generation-layer cache (stricter: query similarity AND context match)
    # ------------------------------------------------------------------
    def get_generation(self, query: str, query_embedding: np.ndarray, chunk_ids: list[str]) -> dict | None:
        ctx_sig = _context_signature(chunk_ids)
        bucket = f"generation:{ctx_sig}"
        match_key = self._find_semantic_match(bucket, query_embedding)
        if match_key is None:
            return None
        cached = self.redis.get(f"{bucket}:data:{match_key}")
        return json.loads(cached) if cached else None

    def set_generation(self, query: str, query_embedding: np.ndarray, chunk_ids: list[str],
                        result: dict) -> None:
        ctx_sig = _context_signature(chunk_ids)
        bucket = f"generation:{ctx_sig}"
        entry_key = hashlib.sha256(query.encode()).hexdigest()[:16]
        self._store_embedding(bucket, entry_key, query_embedding)
        self.redis.set(f"{bucket}:data:{entry_key}", json.dumps(result), ex=GENERATION_CACHE_TTL_SECONDS)

    # ------------------------------------------------------------------
    # Manual invalidation (simple version — clears everything)
    # ------------------------------------------------------------------
    def clear_all(self) -> None:
        """Called when documents change. Simpler than per-source invalidation:
        just flush the whole cache. Fine at demo scale; the tradeoff (a wider
        cache flush than strictly necessary) is worth knowing and mentioning
        as a simplification if asked."""
        self.redis.flushdb()
