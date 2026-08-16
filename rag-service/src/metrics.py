
from prometheus_client import Counter, Histogram, Gauge
from config import ESTIMATED_COST_PER_GENERATION_CALL_USD

# --- Cache hit ratio, split by layer ---
cache_requests_total = Counter(
    "rag_cache_requests_total", "Total cache lookups", ["layer", "result"]
    # layer: retrieval | generation
    # result: hit | miss
)

# --- Latency, split by whether the request was served from cache ---
request_latency_seconds = Histogram(
    "rag_request_latency_seconds", "End-to-end query latency",
    ["cache_status"],  # hit | miss
    buckets=[0.01, 0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10],
)

# --- Reranker usage / fallback rate ---
reranker_outcome_total = Counter(
    "rag_reranker_outcome_total", "Reranker call outcomes", ["outcome"]  # success | fallback
)

# --- Confidence score distribution ---
confidence_score_histogram = Histogram(
    "rag_confidence_score", "Composite confidence score distribution",
    buckets=[0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0],
)

# --- Citation verification pass rate ---
citation_verification_total = Counter(
    "rag_citation_verification_total", "Citation verification outcomes", ["result"]  # verified | unverified
)

# --- Estimated cost saved by cache hits ---
estimated_cost_saved_usd = Counter(
    "rag_estimated_cost_saved_usd_total", "Estimated USD saved by cache hits avoiding LLM calls"
)

# --- Low-confidence / "I don't know" rate ---
answer_outcome_total = Counter(
    "rag_answer_outcome_total", "Answer outcomes", ["outcome"]  # answered | low_confidence | error
)


def record_cache_result(layer: str, hit: bool) -> None:
    cache_requests_total.labels(layer=layer, result="hit" if hit else "miss").inc()
    if hit and layer == "generation":
        estimated_cost_saved_usd.inc(ESTIMATED_COST_PER_GENERATION_CALL_USD)


def record_latency(seconds: float, cache_status: str) -> None:
    request_latency_seconds.labels(cache_status=cache_status).observe(seconds)


def record_reranker_outcome(used_llm: bool) -> None:
    reranker_outcome_total.labels(outcome="success" if used_llm else "fallback").inc()


def record_confidence(score: float) -> None:
    confidence_score_histogram.observe(score)


def record_citation_results(claims: list[dict]) -> None:
    for claim in claims:
        citation_verification_total.labels(result="verified" if claim["verified"] else "unverified").inc()


def record_answer_outcome(outcome: str) -> None:
    answer_outcome_total.labels(outcome=outcome).inc()
