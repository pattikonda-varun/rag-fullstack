"""
bm25_index.py
-------------
Sparse keyword retrieval, built from the SAME chunks as the vector store
(pulled via vector_store.get_all_chunks()) so the two indexes never drift
out of sync — there is exactly one source of truth (Chroma), and BM25 is
rebuilt from it, not maintained as a separate parallel dataset.

BM25 catches exact-term matches that dense embeddings can blur past —
function names, config keys, error codes — which is exactly the kind of
thing internal technical docs are full of.
"""

import pickle
import re
from rank_bm25 import BM25Okapi
from config import BM25_INDEX_PATH


def tokenize(text: str) -> list[str]:
    return re.findall(r"[a-zA-Z0-9_\-\.]+", text.lower())


class BM25Index:
    def __init__(self):
        self.bm25 = None
        self.chunks = []  # parallel list: chunks[i] <-> corpus token list i

    def build(self, chunks: list[dict]) -> None:
        """Rebuilds the index from scratch. Call this after every ingestion pass."""
        self.chunks = chunks
        tokenized_corpus = [tokenize(c["text"]) for c in chunks]
        self.bm25 = BM25Okapi(tokenized_corpus) if tokenized_corpus else None

    def search(self, query: str, top_k: int, allowed_sources: list[str] | None = None) -> list[dict]:
        if self.bm25 is None or not self.chunks:
            return []

        scores = self.bm25.get_scores(tokenize(query))
        scored = list(zip(self.chunks, scores))

        if allowed_sources is not None:
            allowed_set = set(allowed_sources)
            scored = [(c, s) for c, s in scored if c["source"] in allowed_set]

        scored.sort(key=lambda x: x[1], reverse=True)

        results = []
        for chunk, score in scored[:top_k]:
            if score <= 0:
                continue
            result = dict(chunk)
            result["score"] = float(score)
            results.append(result)
        return results

    def save(self, path: str = BM25_INDEX_PATH) -> None:
        with open(path, "wb") as f:
            pickle.dump({"chunks": self.chunks}, f)

    def load(self, path: str = BM25_INDEX_PATH) -> None:
        with open(path, "rb") as f:
            data = pickle.load(f)
        self.build(data["chunks"])
