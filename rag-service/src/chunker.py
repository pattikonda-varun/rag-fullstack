

from config import CHUNK_SIZE, CHUNK_OVERLAP


# ============================================================
# Strategy 1: Fixed-size with overlap (baseline)
# ============================================================
def chunk_fixed(text: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    if chunk_size <= overlap:
        raise ValueError("chunk_size must exceed overlap")
    chunks, start, n = [], 0, len(text)
    while start < n:
        chunk = text[start:start + chunk_size].strip()
        if chunk:
            chunks.append(chunk)
        start += chunk_size - overlap
    return chunks


# ============================================================
# Strategy 2: Recursive / structure-aware
# ============================================================
def chunk_recursive(text: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    """
    Tries to split on natural boundaries first (paragraphs, then sentences),
    only falling back to raw character splitting if a piece is still too big.
    This avoids cutting a sentence or paragraph in half, which fixed-size
    chunking does carelessly.
    """
    separators = ["\n\n", "\n", ". ", " "]
    return _recursive_split(text, chunk_size, overlap, separators)


def _recursive_split(text: str, chunk_size: int, overlap: int, separators: list[str]) -> list[str]:
    text = text.strip()
    if len(text) <= chunk_size:
        return [text] if text else []

    if not separators:
        # no separators left to try — fall back to hard character split
        return chunk_fixed(text, chunk_size, overlap)

    sep = separators[0]
    pieces = text.split(sep)

    chunks = []
    current = ""
    for piece in pieces:
        candidate = (current + sep + piece) if current else piece
        if len(candidate) <= chunk_size:
            current = candidate
        else:
            if current:
                chunks.append(current.strip())
            # this single piece might still be too big -> recurse with the next separator
            if len(piece) > chunk_size:
                chunks.extend(_recursive_split(piece, chunk_size, overlap, separators[1:]))
                current = ""
            else:
                current = piece
    if current:
        chunks.append(current.strip())

    return [c for c in chunks if c]


# ============================================================
# Dispatcher
# ============================================================
STRATEGIES = {"fixed", "recursive"}


def chunk_document_section(section: dict, strategy: str) -> list[dict]:
    """
    Takes one normalized section (from document_loader.py) and chunks it
    using the given strategy. Returns fully-tagged chunk dicts.
    """
    if strategy not in STRATEGIES:
        raise ValueError(f"Unknown chunking strategy: {strategy}. Must be one of {STRATEGIES}")

    text = section["text"]
    raw_chunks = chunk_fixed(text) if strategy == "fixed" else chunk_recursive(text)

    chunks = []
    for i, chunk_text in enumerate(raw_chunks):
        chunks.append({
            "chunk_id": f"{section['source']}::{section.get('section_heading') or 'sec'}::{i}",
            "source": section["source"],
            "text": chunk_text,
            "strategy": strategy,
            "section_heading": section.get("section_heading"),
            "page_number": section.get("page_number"),
            "char_count": len(chunk_text),
        })
    return chunks


def chunk_all_sections(sections: list[dict], strategy: str) -> list[dict]:
    all_chunks = []
    for section in sections:
        all_chunks.extend(chunk_document_section(section, strategy))
    # de-duplicate chunk_ids in case the same heading repeats within a doc
    seen = {}
    for c in all_chunks:
        base_id = c["chunk_id"]
        if base_id in seen:
            seen[base_id] += 1
            c["chunk_id"] = f"{base_id}_{seen[base_id]}"
        else:
            seen[base_id] = 0
    return all_chunks
