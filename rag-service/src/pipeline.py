

import time

from document_loader import process_all_raw, process_and_save, load_all_processed
from chunker import chunk_all_sections
from dedup import filter_duplicates
from embedder import Embedder
from vector_store import VectorStore
from bm25_index import BM25Index
from retrieval import hybrid_retrieve
from reranker import rerank
from generator import generate_answer
from citation_verifier import verify_all_citations
from confidence_scorer import compute_confidence
import metrics as m

from config import DEFAULT_CHUNKING_STRATEGY


class RAGPipeline:
    def __init__(self):
        self.embedder = Embedder()
        self.vector_store = VectorStore()
        self.bm25_index = BM25Index()
        # cache is initialized lazily (needs embedder, and Redis may not be
        # reachable during, e.g., a pure ingestion-only script run)
        self._cache = None

    @property
    def cache(self):
        if self._cache is None:
            from cache import SemanticCache
            self._cache = SemanticCache(self.embedder)
        return self._cache

    # ============================================================
    # Ingestion
    # ============================================================
    def ingest(self, strategy: str = DEFAULT_CHUNKING_STRATEGY, reprocess_raw: bool = True) -> dict:
        """
        Full ingestion pass: raw files -> normalized sections -> chunks ->
        dedup -> embeddings -> vector store + BM25 (rebuilt from the vector
        store, so they can never drift apart).
        """
        sections = process_all_raw() if reprocess_raw else load_all_processed()
        if not sections:
            return {"status": "no_documents_found", "chunks_indexed": 0}

        chunks = chunk_all_sections(sections, strategy=strategy)
        if not chunks:
            return {"status": "no_chunks_produced", "chunks_indexed": 0}

        texts = [c["text"] for c in chunks]
        embeddings = self.embedder.embed_texts(texts)

        existing_embeddings = self.vector_store.get_all_embeddings()
        kept_chunks, kept_embeddings, num_dupes = filter_duplicates(chunks, embeddings, existing_embeddings)

        self.vector_store.add(kept_chunks, kept_embeddings)

        # rebuild BM25 from the vector store's full chunk set — single source of truth
        all_chunks = self.vector_store.get_all_chunks()
        self.bm25_index.build(all_chunks)
        self.bm25_index.save()

        # documents changed -> cached retrieval/generation results may now be stale.
        # Simplification: clear the whole cache rather than tracking per-source
        # invalidation (see cache.py docstring for the tradeoff).
        self.cache.clear_all()

        return {
            "status": "ok",
            "sections_processed": len(sections),
            "chunks_created": len(chunks),
            "duplicates_skipped": num_dupes,
            "chunks_indexed": len(kept_chunks),
            "total_chunks_in_store": len(all_chunks),
        }

    def reindex_source(self, filepath: str, strategy: str = DEFAULT_CHUNKING_STRATEGY) -> dict:
        """Called when a single document is uploaded/updated via Spring Boot's upload endpoint."""
        import os
        filename = os.path.basename(filepath)

        self.vector_store.delete_by_source(filename)

        process_and_save(filepath)
        sections = [s for s in load_all_processed() if s["source"] == filename]
        chunks = chunk_all_sections(sections, strategy=strategy)

        if chunks:
            texts = [c["text"] for c in chunks]
            embeddings = self.embedder.embed_texts(texts)
            self.vector_store.add(chunks, embeddings)

        all_chunks = self.vector_store.get_all_chunks()
        self.bm25_index.build(all_chunks)
        self.bm25_index.save()
        self.cache.clear_all()

        return {"status": "ok", "source": filename, "chunks_reindexed": len(chunks)}

    # ============================================================
    # Query
    # ============================================================
    def query(self, question: str, allowed_sources: list[str] | None = None,
              strategy: str = DEFAULT_CHUNKING_STRATEGY) -> dict:
        start_time = time.time()
        query_embedding = self.embedder.embed_query(question)

        # ---- Retrieval cache ----
        cached_chunks = self.cache.get_retrieval(question, query_embedding)
        if cached_chunks is not None:
            m.record_cache_result("retrieval", hit=True)
            reranked_chunks = cached_chunks
        else:
            m.record_cache_result("retrieval", hit=False)
            fused = hybrid_retrieve(question, query_embedding, self.vector_store, self.bm25_index,
                                     allowed_sources=allowed_sources)
            reranked_chunks, reranker_used = rerank(question, fused)
            m.record_reranker_outcome(reranker_used)
            self.cache.set_retrieval(question, query_embedding, reranked_chunks)

        chunk_ids = [c["chunk_id"] for c in reranked_chunks]

        # ---- Generation cache ----
        cached_generation = self.cache.get_generation(question, query_embedding, chunk_ids)
        if cached_generation is not None:
            m.record_cache_result("generation", hit=True)
            m.record_latency(time.time() - start_time, cache_status="hit")
            m.record_answer_outcome("answered")
            return cached_generation
        m.record_cache_result("generation", hit=False)

        # ---- Full generation + verification + confidence path ----
        generation_result = generate_answer(question, reranked_chunks)
        citation_result = verify_all_citations(generation_result["answer"], generation_result["context_used"])
        m.record_citation_results(citation_result["claims"])

        confidence = compute_confidence(reranked_chunks, citation_result)
        m.record_confidence(confidence["composite_score"])

        if confidence["is_low_confidence"]:
            structured_response = {
                "answer": None,
                "status": "low_confidence",
                "message": "I couldn't find a confident answer to this in the indexed documents.",
                "what_was_found": [
                    {"source": c["source"], "section_heading": c.get("section_heading")}
                    for c in reranked_chunks[:3]
                ],
                "confidence": confidence,
                "suggestion": "Consider checking these documents manually, or rephrasing the question.",
            }
            m.record_latency(time.time() - start_time, cache_status="miss")
            m.record_answer_outcome("low_confidence")
            return structured_response

        result = {
            "answer": generation_result["answer"],
            "status": "answered",
            "sources": generation_result["context_used"],
            "citations": citation_result["claims"],
            "confidence": confidence,
        }
        self.cache.set_generation(question, query_embedding, chunk_ids, result)
        m.record_latency(time.time() - start_time, cache_status="miss")
        m.record_answer_outcome("answered")
        return result
