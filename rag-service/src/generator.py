
from groq import Groq
from config import GROQ_API_KEY, GENERATION_MODEL, LLM_TEMPERATURE

client = Groq(api_key=GROQ_API_KEY)


SYSTEM_PROMPT = """You are an internal documentation assistant. Answer the question using ONLY \
the numbered context blocks provided. Rules:
- Cite every factual claim with its source using bracketed numbers, e.g. [1], [2].
- If multiple sources support a claim, cite all of them, e.g. [1][3].
- If the context does not contain enough information to answer, say so explicitly \
instead of guessing or using outside knowledge.
- Do not use any knowledge beyond what's in the context blocks below."""


def _build_context_block(chunks: list[dict]) -> str:
    parts = []
    for i, chunk in enumerate(chunks, start=1):
        heading = f" ({chunk['section_heading']})" if chunk.get("section_heading") else ""
        page = f", page {chunk['page_number']}" if chunk.get("page_number") else ""
        parts.append(f"[{i}] Source: {chunk['source']}{heading}{page}\n{chunk['text']}")
    return "\n\n".join(parts)


def generate_answer(question: str, chunks: list[dict]) -> dict:
    """
    Returns:
      {
        "answer": str,              # the generated text, with [n] citations inline
        "context_used": [ {index, chunk_id, source, ...}, ... ]   # numbering key, for citation verification
      }
    """
    if not chunks:
        return {
            "answer": "I don't have enough information to answer that — no relevant documents were found.",
            "context_used": [],
        }

    context_block = _build_context_block(chunks)
    user_prompt = f"Context:\n{context_block}\n\nQuestion: {question}"

    response = client.chat.completions.create(
        model=GENERATION_MODEL,
        temperature=LLM_TEMPERATURE,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
    )

    answer_text = response.choices[0].message.content

    context_used = [
        {"index": i, "chunk_id": c["chunk_id"], "source": c["source"],
         "section_heading": c.get("section_heading"), "page_number": c.get("page_number"),
         "text": c["text"]}
        for i, c in enumerate(chunks, start=1)
    ]

    return {"answer": answer_text, "context_used": context_used}
