"""Dense vectors. Sentence Transformers is the default; hashing is the offline fallback."""

import hashlib
import math
import re

from app.core.config import get_settings

_embedder: "Embedder | None" = None


class Embedder:
    dim: int

    def embed(self, texts: list[str]) -> list[list[float]]:
        raise NotImplementedError


class HashingEmbedder(Embedder):
    """Feature hashing. Deterministic, and weaker than a neural embedding model."""

    dim = 64

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._one(text) for text in texts]

    def _one(self, text: str) -> list[float]:
        vector = [0.0] * self.dim
        tokens = re.findall(r"[a-z0-9]+", text.lower()) or ["empty"]
        for token in tokens:
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            index = int.from_bytes(digest[:4], "little") % self.dim
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            vector[index] += sign
        norm = math.sqrt(sum(value * value for value in vector)) or 1.0
        return [value / norm for value in vector]


class SentenceTransformerEmbedder(Embedder):
    def __init__(self, model_name: str) -> None:
        from sentence_transformers import SentenceTransformer

        self.model = SentenceTransformer(model_name)
        self.dim = int(self.model.get_sentence_embedding_dimension())

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors = self.model.encode(texts, normalize_embeddings=True)
        return [vector.tolist() for vector in vectors]


def get_embedder() -> Embedder:
    global _embedder
    if _embedder is None:
        settings = get_settings()
        if settings.embedding_backend == "hashing":
            _embedder = HashingEmbedder()
        elif settings.embedding_backend == "sentence_transformers":
            _embedder = SentenceTransformerEmbedder(settings.embedding_model)
        else:
            raise ValueError(f"Unknown embedding backend: {settings.embedding_backend}")
    return _embedder


def reset_embedder() -> None:
    global _embedder
    _embedder = None
