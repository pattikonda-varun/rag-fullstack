
from config import (
    DENSE_TOP_K, SPARSE_TOP_K, RRF_K_CONSTANT,
    RRF_DENSE_WEIGHT, RRF_SPARSE_WEIGHT, FUSION_TOP_K,
)


def reciprocal_rank_fusion(dense_results: list[dict], sparse_results: list[dict],
                            dense_weight: float = RRF_DENSE_WEIGHT,
                            sparse_weight: float = RRF_SPARSE_WEIGHT,
                            k: int = RRF_K_CONSTANT,
                            top_k: int = FUSION_TOP_K) -> list[dict]:
    """
    dense_results / sparse_results: lists of chunk dicts, already sorted
    best-first, each with a "chunk_id".

    Returns a single fused list, sorted by fused RRF score, each chunk
    tagged with which retrieval method(s) surfaced it (useful for
    debugging/eval — "was this found by dense, sparse, or both?").
    """
    rrf_scores: dict[str, float] = {}
    chunk_lookup: dict[str, dict] = {}
    found_by: dict[str, set] = {}

    for rank, chunk in enumerate(dense_results):
        cid = chunk["chunk_id"]
        rrf_scores[cid] = rrf_scores.get(cid, 0.0) + dense_weight / (k + rank + 1)
        chunk_lookup[cid] = chunk
        found_by.setdefault(cid, set()).add("dense")

    for rank, chunk in enumerate(sparse_results):
        cid = chunk["chunk_id"]
        rrf_scores[cid] = rrf_scores.get(cid, 0.0) + sparse_weight / (k + rank + 1)
        if cid not in chunk_lookup:
            chunk_lookup[cid] = chunk
        found_by.setdefault(cid, set()).add("sparse")

    fused = []
    for cid, score in rrf_scores.items():
        chunk = dict(chunk_lookup[cid])
        chunk["rrf_score"] = score
        chunk["found_by"] = sorted(found_by[cid])
        fused.append(chunk)

    fused.sort(key=lambda c: c["rrf_score"], reverse=True)
    return fused[:top_k]


def hybrid_retrieve(query: str, query_embedding, vector_store, bm25_index,
                     allowed_sources: list[str] | None = None,
                     dense_top_k: int = DENSE_TOP_K,
                     sparse_top_k: int = SPARSE_TOP_K,
                     fusion_top_k: int = FUSION_TOP_K) -> list[dict]:
    """
    Full retrieval step: dense search + sparse search + RRF fusion.
    `allowed_sources` (from Spring Boot's RBAC layer) is passed through to
    BOTH searches so permission filtering happens at retrieval time, not
    as a post-hoc filter on the final answer.
    """
    dense_results = vector_store.search(query_embedding, top_k=dense_top_k, allowed_sources=allowed_sources)
    sparse_results = bm25_index.search(query, top_k=sparse_top_k, allowed_sources=allowed_sources)

    fused = reciprocal_rank_fusion(dense_results, sparse_results, top_k=fusion_top_k)
    return fused
