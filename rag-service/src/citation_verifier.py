"""
citation_verifier.py
---------------------
After generation, extracts each [n] citation and the sentence/claim it's
attached to, then asks an LLM-as-judge: does chunk n actually support this
claim? Flags citations that don't hold up.

This is the quality layer most RAG systems skip — an LLM can cite a chunk
that doesn't actually say what the claim says (a subtle form of
hallucination that LOOKS grounded because there's a citation, but isn't).
"""

import json
import re
from groq import Groq
from config import GROQ_API_KEY, RERANK_JUDGE_MODEL

client = Groq(api_key=GROQ_API_KEY)


CITATION_PATTERN = re.compile(r"([^.!?]*\[(\d+)\][^.!?]*[.!?])")


def extract_citation_claims(answer_text: str) -> list[dict]:
    """
    Pulls out each sentence containing a citation marker, paired with the
    citation number(s) it references. A sentence with [1][3] produces two
    separate claim-citation pairs (one per number), since each needs
    independent verification.
    """
    claims = []
    for match in CITATION_PATTERN.finditer(answer_text):
        sentence = match.group(1).strip()
        citation_nums = re.findall(r"\[(\d+)\]", sentence)
        for num in citation_nums:
            claims.append({"claim": sentence, "citation_index": int(num)})
    return claims


VERIFY_PROMPT_TEMPLATE = """Does the source text support the claim below? The claim does not need to \
match the source text word-for-word — if the source text conveys the same meaning, a close \
paraphrase, or clearly implies the claim, that counts as support. Only answer "no" if the source \
text is unrelated to the claim or contradicts it.

Claim: {claim}

Source text: {source_text}

Answer with ONLY "yes" or "no"."""


def verify_citation(claim: str, source_text: str) -> bool:
    try:
        response = client.chat.completions.create(
            model=RERANK_JUDGE_MODEL,
            temperature=0,
            messages=[{"role": "user", "content": VERIFY_PROMPT_TEMPLATE.format(
                claim=claim, source_text=source_text)}],
        )
        answer = response.choices[0].message.content.strip().lower()
        return answer.startswith("yes")
    except Exception:
        # if verification itself fails, don't silently mark it as verified —
        # treat as unverified so it's visible in the confidence score, not hidden
        return False


def verify_all_citations(answer_text: str, context_used: list[dict]) -> dict:
    """
    Returns:
      {
        "claims": [ {claim, citation_index, source, verified: bool}, ... ],
        "total_claims": int,
        "verified_claims": int,
        "citation_coverage": float   # verified / total, 1.0 if no citations were needed
      }
    """
    claims = extract_citation_claims(answer_text)
    context_by_index = {c["index"]: c for c in context_used}

    verified_results = []
    for item in claims:
        idx = item["citation_index"]
        source_chunk = context_by_index.get(idx)
        if source_chunk is None:
            verified_results.append({**item, "source": None, "verified": False})
            continue
        is_verified = verify_citation(item["claim"], source_chunk["text"])
        verified_results.append({**item, "source": source_chunk["source"], "verified": is_verified})

    total = len(verified_results)
    verified_count = sum(1 for r in verified_results if r["verified"])
    coverage = (verified_count / total) if total > 0 else 1.0

    return {
        "claims": verified_results,
        "total_claims": total,
        "verified_claims": verified_count,
        "citation_coverage": coverage,
    }
