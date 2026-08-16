"""
dedup.py
--------
Before inserting a new chunk into the vector store, check whether a
near-duplicate (cosine similarity > threshold) already exists. If so,
skip it — this stops the same fact appearing in multiple source docs
from eating multiple context-window slots at retrieval time.

Cosine similarity here is a plain dot product because embeddings are
already L2-normalized (see embedder.py).
"""

import numpy as np
from config import DEDUP_SIMILARITY_THRESHOLD


def find_duplicates(new_embeddings: np.ndarray, existing_embeddings: np.ndarray,
                     threshold: float = DEDUP_SIMILARITY_THRESHOLD) -> list[bool]:

    if existing_embeddings is None or len(existing_embeddings) == 0:
        return [False] * len(new_embeddings)

    # (n, dim) @ (dim, m) -> (n, m) similarity matrix
    sims = new_embeddings @ existing_embeddings.T
    max_sims = sims.max(axis=1)
    return [bool(s > threshold) for s in max_sims]


def filter_duplicates(chunks: list[dict], embeddings: np.ndarray,
                       existing_embeddings: np.ndarray) -> tuple[list[dict], np.ndarray, int]:

    is_dup = find_duplicates(embeddings, existing_embeddings)

    kept_chunks, kept_embeddings = [], []
    for chunk, emb, dup in zip(chunks, embeddings, is_dup):
        if not dup:
            kept_chunks.append(chunk)
            kept_embeddings.append(emb)

    num_skipped = len(chunks) - len(kept_chunks)
    kept_embeddings_arr = np.array(kept_embeddings) if kept_embeddings else np.empty((0, embeddings.shape[1]))
    return kept_chunks, kept_embeddings_arr, num_skipped
