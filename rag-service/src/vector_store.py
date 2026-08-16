

import chromadb
from config import CHROMA_DIR


class VectorStore:
    def __init__(self, collection_name: str = "docs"):
        self.client = chromadb.PersistentClient(path=CHROMA_DIR)
        self.collection = self.client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"},
        )

    def get_all_embeddings(self):
        """Used by dedup.py to check new chunks against everything already indexed."""
        result = self.collection.get(include=["embeddings"])
        embeddings = result.get("embeddings")
        if embeddings is None or len(embeddings) == 0:
            return None
        import numpy as np
        return np.array(embeddings)

    def add(self, chunks: list[dict], embeddings) -> None:
        """
        chunks: list of dicts with chunk_id, source, text, strategy, section_heading, page_number, char_count
        embeddings: numpy array aligned 1:1 with chunks
        """
        if len(chunks) == 0:
            return

        ids = [c["chunk_id"] for c in chunks]
        documents = [c["text"] for c in chunks]
        metadatas = [{
            "source": c["source"],
            "strategy": c["strategy"],
            "section_heading": c.get("section_heading") or "",
            "page_number": c.get("page_number") or -1,
            "char_count": c["char_count"],
        } for c in chunks]

        self.collection.add(
            ids=ids,
            embeddings=embeddings.tolist(),
            documents=documents,
            metadatas=metadatas,
        )

    def search(self, query_embedding, top_k: int, allowed_sources: list[str] | None = None) -> list[dict]:
        """
        Dense similarity search. If `allowed_sources` is provided (RBAC filter
        from Spring Boot), only chunks from those source documents are
        eligible — filtering happens INSIDE the query, not after, so a user
        without permission never sees even a snippet of a restricted doc.
        """
        where_filter = {"source": {"$in": allowed_sources}} if allowed_sources else None

        results = self.collection.query(
            query_embeddings=[query_embedding.tolist()],
            n_results=top_k,
            where=where_filter,
        )

        chunks = []
        ids = results["ids"][0]
        docs = results["documents"][0]
        metas = results["metadatas"][0]
        dists = results["distances"][0]  # cosine distance -> similarity = 1 - distance

        for chunk_id, text, meta, dist in zip(ids, docs, metas, dists):
            chunks.append({
                "chunk_id": chunk_id,
                "text": text,
                "source": meta["source"],
                "section_heading": meta.get("section_heading") or None,
                "page_number": meta.get("page_number") if meta.get("page_number", -1) != -1 else None,
                "strategy": meta.get("strategy"),
                "score": 1 - dist,
            })
        return chunks

    def delete_by_source(self, source: str) -> None:
        """Used when a document is deleted/re-uploaded — removes its old chunks before re-indexing."""
        self.collection.delete(where={"source": source})

    def get_all_chunks(self) -> list[dict]:
        """Used to (re)build the BM25 index so it stays in sync with the vector store."""
        result = self.collection.get(include=["documents", "metadatas"])
        chunks = []
        for chunk_id, text, meta in zip(result["ids"], result["documents"], result["metadatas"]):
            chunks.append({
                "chunk_id": chunk_id,
                "text": text,
                "source": meta["source"],
                "section_heading": meta.get("section_heading") or None,
                "page_number": meta.get("page_number") if meta.get("page_number", -1) != -1 else None,
                "strategy": meta.get("strategy"),
            })
        return chunks
