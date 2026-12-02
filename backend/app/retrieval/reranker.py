from abc import ABC, abstractmethod
from typing import List, Tuple
from app.indexing.tokenizers import tokenize_code


class Reranker(ABC):
    @abstractmethod
    def rerank(self, query: str, texts: List[str], batch_size: int = 32) -> List[float]:
        """Score (query, text) pairs and return list of confidence scores in [0.0, 1.0]."""
        pass


class FakeReranker(Reranker):
    """
    Lexical overlap reranker for testing and fast local evaluation (§0.5).
    Computes query coverage, term overlap frequency, and path relevance.
    """
    def rerank(self, query: str, texts: List[str], batch_size: int = 32) -> List[float]:
        q_tokens = [t.lower() for t in tokenize_code(query) if len(t) > 2]
        if not q_tokens:
            return [0.0] * len(texts)

        q_set = set(q_tokens)
        scores: List[float] = []
        for text in texts:
            t_lower = text.lower()
            d_tokens = set(tokenize_code(text))
            if not d_tokens:
                scores.append(0.0)
                continue

            intersection = q_set.intersection(d_tokens)
            coverage = len(intersection) / len(q_set) if q_set else 0.0

            # Count occurrences of query terms in the text
            raw_hits = sum(t_lower.count(qt) for qt in q_set)
            hit_score = min(1.0, raw_hits / 5.0)

            # Weight coverage heavily so comprehensive implementations win over 2-line imports
            score = round(0.65 * coverage + 0.35 * hit_score, 4)
            scores.append(score)

        return scores


class BGEReranker(Reranker):
    """
    Production Cross-Encoder reranker (BAAI/bge-reranker-large).
    Loaded lazily with fp16 on CUDA, max_length=512, sigmoid output.
    """
    def __init__(self, model_name: str = "BAAI/bge-reranker-large"):
        self.model_name = model_name
        self._model = None

    def _load_model(self):
        if self._model is None:
            from sentence_transformers import CrossEncoder
            import torch
            device = "cuda" if torch.cuda.is_available() else "cpu"
            self._model = CrossEncoder(
                self.model_name,
                max_length=512,
                device=device,
            )

    def rerank(self, query: str, texts: List[str], batch_size: int = 32) -> List[float]:
        self._load_model()
        pairs = [[query, text] for text in texts]
        raw_scores = self._model.predict(
            pairs,
            batch_size=batch_size,
            show_progress_bar=False,
        )
        import torch
        # Apply sigmoid to normalize logit outputs into [0.0, 1.0]
        t_scores = torch.tensor(raw_scores)
        probabilities = torch.sigmoid(t_scores).tolist()
        return [float(p) for p in probabilities]
