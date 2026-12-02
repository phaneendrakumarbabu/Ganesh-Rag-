import hashlib
import numpy as np
from abc import ABC, abstractmethod
from typing import List, Optional
from functools import lru_cache


class Embedder(ABC):
    @abstractmethod
    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        """Embed a list of document strings."""
        pass

    @abstractmethod
    def embed_query(self, query: str) -> List[float]:
        """Embed a search query string."""
        pass


class FakeEmbedder(Embedder):
    """
    Deterministic pseudo-embedding for testing without model downloads (§0.5).
    Maps text to normalized hash vectors with fixed dimensions.
    """
    def __init__(self, dimension: int = 1024):
        self.dimension = dimension

    def _hash_vector(self, text: str) -> List[float]:
        seed = int(hashlib.md5(text.encode("utf-8")).hexdigest()[:8], 16)
        rng = np.random.default_rng(seed)
        vec = rng.standard_normal(self.dimension)
        norm = np.linalg.norm(vec)
        if norm > 0:
            vec = vec / norm
        return vec.tolist()

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        return [self._hash_vector(t) for t in texts]

    def embed_query(self, query: str) -> List[float]:
        return self._hash_vector(query)


class BGEEmbedder(Embedder):
    """
    Production BGE large embedding model (BAAI/bge-large-en-v1.5).
    Loaded lazily with fp16 when CUDA is available, query instruction prefix, and LRU cache.
    """
    QUERY_PREFIX = "Represent this sentence for searching relevant passages: "

    def __init__(self, model_name: str = "BAAI/bge-large-en-v1.5", cache_size: int = 1024):
        self.model_name = model_name
        self.cache_size = cache_size
        self._model = None

    def _load_model(self):
        if self._model is None:
            from sentence_transformers import SentenceTransformer
            import torch
            device = "cuda" if torch.cuda.is_available() else "cpu"
            self._model = SentenceTransformer(self.model_name, device=device)
            if device == "cuda":
                self._model = self._model.half()

    def embed_documents(self, texts: List[str], batch_size: int = 32) -> List[List[float]]:
        self._load_model()
        vectors = self._model.encode(
            texts,
            batch_size=batch_size,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        return vectors.tolist()

    def embed_query(self, query: str) -> List[float]:
        prefixed = f"{self.QUERY_PREFIX}{query}"
        return self._cached_query(prefixed)

    @lru_cache(maxsize=1024)
    def _cached_query(self, query: str) -> List[float]:
        self._load_model()
        vector = self._model.encode(
            [query],
            normalize_embeddings=True,
            show_progress_bar=False,
        )[0]
        return vector.tolist()
