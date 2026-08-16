"""
confidence_scorer.py
---------------------
Combines two independent signals into one composite confidence score:

  1. retrieval_confidence  -> how strong were the top retrieved chunks?
  2. citation_coverage     -> what % of claims have a verified citation?

If the composite score falls below LOW_CONFIDENCE_THRESHOLD, the caller
(pipeline.py) should use the graceful "I don't know" structured response
instead of returning the generated answer as-is.
"""

from config import LOW_CONFIDENCE_THRESHOLD

# Weights for the composite score — citation accuracy weighted higher since
# an ungrounded answer is the worst failure mode.
WEIGHTS = {"retrieval": 0.45, "citation": 0.55}


def score_retrieval_confidence(reranked_chunks: list[dict]) -> float:
    """
    Weighted average of the reranked chunks' relevance scores, weighted by
    rank position (chunk #1 counts far more than chunk #5).

    WHY weighted, not a plain average: with a plain average, an excellent
    exact-match top chunk gets dragged down whenever chunks #3-5 are
    mediocre filler — which happens often, since RRF fusion doesn't always
    have 5 truly great candidates for a narrow query. But the generator
    mostly answers from the top 1-2 chunks anyway, so the score should
    reflect that reality: a great #1 match should read as high confidence
    even if #4 and #5 are weak.

    Weights decay harmonically (1, 1/2, 1/3, 1/4, 1/5), normalized to sum
    to 1 — chunk #1 gets roughly 3x the influence of chunk #5.
    """
    if not reranked_chunks:
        return 0.0

    n = len(reranked_chunks)
    raw_weights = [1.0 / (i + 1) for i in range(n)]
    total_weight = sum(raw_weights)
    weights = [w / total_weight for w in raw_weights]

    if "rerank_score" in reranked_chunks[0]:
        scores = [c["rerank_score"] / 10.0 for c in reranked_chunks]
    else:
        top_score = reranked_chunks[0].get("rrf_score", 1.0) or 1.0
        scores = [
            min(c.get("rrf_score", 0) / top_score, 1.0) if top_score > 0 else 0.0
            for c in reranked_chunks
        ]

    weighted_avg = sum(s * w for s, w in zip(scores, weights))
    return min(weighted_avg, 1.0)


def compute_confidence(reranked_chunks: list[dict], citation_result: dict) -> dict:
    retrieval_conf = score_retrieval_confidence(reranked_chunks)
    citation_cov = citation_result["citation_coverage"]

    composite = WEIGHTS["retrieval"] * retrieval_conf + WEIGHTS["citation"] * citation_cov

    return {
        "composite_score": round(composite, 3),
        "retrieval_confidence": round(retrieval_conf, 3),
        "citation_coverage": round(citation_cov, 3),
        "is_low_confidence": composite < LOW_CONFIDENCE_THRESHOLD,
    }
