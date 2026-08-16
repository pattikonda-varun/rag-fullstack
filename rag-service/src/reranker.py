

import json
import re
from groq import Groq

from config import (
    GROQ_API_KEY, RERANK_JUDGE_MODEL, RERANK_CHUNK_PREVIEW_CHARS, RERANK_TOP_K,
)

client = Groq(api_key=GROQ_API_KEY)


RERANK_PROMPT_TEMPLATE = """You are a relevance-scoring assistant. Score how relevant each numbered \
chunk is to the question, on a scale of 0-10 (10 = directly answers it, 0 = irrelevant).

Question: {question}

Chunks:
{chunks_block}

Respond with ONLY a JSON array, no explanation, no markdown fences. Format:
[{{"chunk_num": 1, "score": 8}}, {{"chunk_num": 2, "score": 3}}, ...]
You must include a score for every chunk number listed above."""


def _build_chunks_block(chunks: list[dict]) -> str:
    lines = []
    for i, chunk in enumerate(chunks, start=1):
        preview = chunk["text"][:RERANK_CHUNK_PREVIEW_CHARS]
        lines.append(f"[{i}] {preview}")
    return "\n\n".join(lines)


def _parse_scores(raw_response: str, num_chunks: int) -> list[dict] | None:
    """Strips markdown fences defensively, parses JSON, validates shape. Returns None on any failure."""
    cleaned = re.sub(r"^```(json)?|```$", "", raw_response.strip(), flags=re.MULTILINE).strip()
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        return None

    if not isinstance(parsed, list) or len(parsed) < num_chunks:
        return None

    for item in parsed:
        if "chunk_num" not in item or "score" not in item:
            return None

    return parsed


def rerank(question: str, candidates: list[dict], top_k: int = RERANK_TOP_K) -> tuple[list[dict], bool]:
    """
    candidates: RRF-fused top-10 chunk dicts.
    Returns (top_k chunks reranked, used_llm_reranker: bool) — the bool lets
    callers/metrics know whether the reranker actually ran or we fell back.
    """
    if not candidates:
        return [], False

    prompt = RERANK_PROMPT_TEMPLATE.format(
        question=question,
        chunks_block=_build_chunks_block(candidates),
    )

    try:
        response = client.chat.completions.create(
            model=RERANK_JUDGE_MODEL,
            temperature=0,
            messages=[{"role": "user", "content": prompt}],
        )
        raw = response.choices[0].message.content
        scores = _parse_scores(raw, len(candidates))

        if scores is None:
            raise ValueError("malformed reranker output")

        score_map = {item["chunk_num"]: item["score"] for item in scores}
        indexed = [
            (candidates[i - 1], score_map.get(i, 0))
            for i in range(1, len(candidates) + 1)
            if i in score_map
        ]
        indexed.sort(key=lambda pair: pair[1], reverse=True)

        reranked = []
        for chunk, score in indexed[:top_k]:
            chunk = dict(chunk)
            chunk["rerank_score"] = score
            reranked.append(chunk)

        return reranked, True

    except Exception:
        # graceful degradation: fall back to RRF order, don't fail the query
        return candidates[:top_k], False
