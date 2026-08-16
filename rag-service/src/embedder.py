

from sentence_transformers import SentenceTransformer
from config import EMBEDDING_MODEL_NAME
import numpy as np


class Embedder:
    def __init__(self, model_name: str = EMBEDDING_MODEL_NAME):
        # Downloads the model once on first run, then caches it locally
        # inside the container (or your machine, if running outside Docker).
        self.model = SentenceTransformer(model_name)

    def embed_texts(self, texts: list[str]) -> np.ndarray:
        return self.model.encode(
            texts,
            convert_to_numpy=True,
            show_progress_bar=False,
            normalize_embeddings=True,  # so cosine similarity == plain dot product everywhere else in the codebase
        )

    def embed_query(self, query: str) -> np.ndarray:
        return self.embed_texts([query])[0]
