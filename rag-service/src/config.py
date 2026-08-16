"""
config.py
---------
Every tunable value lives here. Nothing else in the codebase should hardcode
a threshold, model name, or path — change behavior by editing this file only.
"""

import os
from dotenv import load_dotenv

load_dotenv()

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DATA_DIR = os.path.join(_PROJECT_ROOT, "data")
RAW_DIR = os.path.join(DATA_DIR, "raw")
PROCESSED_DIR = os.path.join(DATA_DIR, "processed")
CHROMA_DIR = os.path.join(DATA_DIR, "chroma")
BM25_INDEX_PATH = os.path.join(DATA_DIR, "bm25_index.pkl")


EMBEDDING_MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
EMBEDDING_DIM = 384

# ============================================================
# Chunking
# ============================================================
CHUNK_SIZE = 500
CHUNK_OVERLAP = 50

DEFAULT_CHUNKING_STRATEGY = "recursive"     # "fixed" | "recursive"

# ============================================================
# Deduplication
# ============================================================
DEDUP_SIMILARITY_THRESHOLD = 0.95

# ============================================================
# Retrieval
# ============================================================
DENSE_TOP_K = 10
SPARSE_TOP_K = 10
RRF_K_CONSTANT = 60          # standard RRF smoothing constant
RRF_DENSE_WEIGHT = 0.7
RRF_SPARSE_WEIGHT = 0.3
FUSION_TOP_K = 10            # candidates handed to reranker
RERANK_TOP_K = 5             # final chunks handed to generation

# ============================================================
# LLM (Groq — free/fast inference over open-source models)
# ============================================================
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GENERATION_MODEL = "llama-3.1-8b-instant"
RERANK_JUDGE_MODEL = "llama-3.1-8b-instant"
LLM_TEMPERATURE = 0.2
RERANK_CHUNK_PREVIEW_CHARS = 300   # truncate chunk text in rerank prompt to keep it small

# ============================================================
# Confidence / thresholds
# ============================================================
LOW_CONFIDENCE_THRESHOLD = 0.45     # below this -> "I don't know" structured response
MIN_RETRIEVAL_SCORE_FOR_CONFIDENCE = 0.3

# ============================================================
# Cache (embedded in pipeline, backed by Redis)
# ============================================================
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
SEMANTIC_CACHE_SIMILARITY_THRESHOLD = 0.95   # for matching a new query to a cached one
RETRIEVAL_CACHE_TTL_SECONDS = 60 * 60 * 24        # 1 day
GENERATION_CACHE_TTL_SECONDS = 60 * 60 * 24       # 1 day

# ============================================================
# Cost tracking (rough estimate, for the "cost saved" metric)
# ============================================================
ESTIMATED_COST_PER_GENERATION_CALL_USD = 0.0005   # placeholder estimate for dashboard math
