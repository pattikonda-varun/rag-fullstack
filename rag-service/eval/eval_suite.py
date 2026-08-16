

import sys
import os
import json

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from pipeline import RAGPipeline
from groq import Groq
from config import GROQ_API_KEY, RERANK_JUDGE_MODEL

client = Groq(api_key=GROQ_API_KEY)

GOLDEN_SET_PATH = os.path.join(os.path.dirname(__file__), "golden_set.json")


CORRECTNESS_PROMPT = """Golden answer: {golden}

Model answer: {actual}

Does the model answer convey the same key information as the golden answer? \
Respond with ONLY a number 0-10 (10 = fully correct, 0 = completely wrong or missing)."""


def score_correctness(golden_answer: str, actual_answer: str) -> float:
    try:
        response = client.chat.completions.create(
            model=RERANK_JUDGE_MODEL,
            temperature=0,
            messages=[{"role": "user", "content": CORRECTNESS_PROMPT.format(
                golden=golden_answer, actual=actual_answer)}],
        )
        raw = response.choices[0].message.content.strip()
        import re
        num_match = re.search(r"\d+(\.\d+)?", raw)
        return float(num_match.group()) / 10.0 if num_match else 0.5
    except Exception:
        return 0.0


def score_retrieval_relevance(expected_sources: list[str], retrieved_sources: list[str]) -> float:
    if not expected_sources:
        return 1.0
    hits = sum(1 for s in expected_sources if s in retrieved_sources)
    return hits / len(expected_sources)


def run_eval(golden_set_path: str = GOLDEN_SET_PATH) -> dict:
    with open(golden_set_path, "r") as f:
        golden_set = json.load(f)

    pipeline = RAGPipeline()
    results = []

    for case in golden_set:
        response = pipeline.query(case["question"])

        if response.get("status") == "low_confidence":
            results.append({
                "question": case["question"], "status": "low_confidence",
                "correctness": 0.0, "faithfulness": 0.0,
                "retrieval_relevance": 0.0, "citation_accuracy": 0.0,
            })
            continue

        retrieved_sources = [s["source"] for s in response.get("sources", [])]
        correctness = score_correctness(case["golden_answer"], response["answer"])
        retrieval_relevance = score_retrieval_relevance(case.get("expected_sources", []), retrieved_sources)

        citations = response.get("citations", [])
        faithfulness = (sum(1 for c in citations if c["verified"]) / len(citations)) if citations else 1.0

        results.append({
            "question": case["question"],
            "status": "answered",
            "correctness": round(correctness, 3),
            "faithfulness": round(faithfulness, 3),
            "retrieval_relevance": round(retrieval_relevance, 3),
            "citation_accuracy": round(faithfulness, 3),
        })

    avg = lambda key: round(sum(r[key] for r in results) / len(results), 3) if results else 0.0

    summary = {
        "num_cases": len(results),
        "avg_correctness": avg("correctness"),
        "avg_faithfulness": avg("faithfulness"),
        "avg_retrieval_relevance": avg("retrieval_relevance"),
        "avg_citation_accuracy": avg("citation_accuracy"),
        "results": results,
    }
    return summary


if __name__ == "__main__":
    summary = run_eval()
    print(json.dumps(summary, indent=2))
