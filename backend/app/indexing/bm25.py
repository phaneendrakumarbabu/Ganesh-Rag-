import os
import shutil
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import bm25s
from app.models.chunk import Chunk
from app.indexing.tokenizers import tokenize_code, tokenize_text


PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent
DEFAULT_BM25_DIR = PROJECT_ROOT / "data" / "bm25"


class BM25Index:
    """
    Per-collection BM25 index using bm25s.
    Persisted to disk and loaded into memory when active.
    """
    def __init__(self, storage_dir: Optional[Path] = None):
        self.storage_dir = storage_dir or DEFAULT_BM25_DIR
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self._retrievers: Dict[str, bm25s.BM25] = {}
        self._doc_ids: Dict[str, List[str]] = {}

    def _get_collection_dir(self, collection_id: str) -> Path:
        return self.storage_dir / collection_id

    def build_index(self, collection_id: str, chunks: List[Chunk]):
        """Index a list of chunks for a collection using bm25s."""
        if not chunks:
            return

        corpus_records: List[str] = []
        doc_ids: List[str] = []
        tokenized_corpus: List[List[str]] = []

        for c in chunks:
            # Index filepath + filename + symbol_name + content according to §6
            fp = c.filepath or ""
            fn = c.filename or ""
            sym = c.symbol_name or ""
            text = f"{fp} {fn} {sym} {c.content}"

            if c.source_type == "research_paper":
                tokens = tokenize_text(text)
            else:
                tokens = tokenize_code(text)

            tokenized_corpus.append(tokens)
            doc_ids.append(c.chunk_id)

        retriever = bm25s.BM25(corpus=doc_ids)
        retriever.index(tokenized_corpus)

        self._retrievers[collection_id] = retriever
        self._doc_ids[collection_id] = doc_ids

        # Persist to disk
        col_dir = self._get_collection_dir(collection_id)
        col_dir.mkdir(parents=True, exist_ok=True)
        retriever.save(str(col_dir))

    index_chunks = build_index

    def load_index(self, collection_id: str) -> bool:
        """Load an existing collection index from disk if present."""
        if collection_id in self._retrievers:
            return True

        col_dir = self._get_collection_dir(collection_id)
        if not col_dir.exists():
            return False

        try:
            retriever = bm25s.BM25.load(str(col_dir), load_corpus=True)
            self._retrievers[collection_id] = retriever
            self._doc_ids[collection_id] = list(retriever.corpus)
            return True
        except Exception:
            return False

    def query(
        self,
        collection_id: str,
        query: str,
        top_k: int = 50,
        source_type: Optional[str] = None,
    ) -> List[Tuple[str, float, int]]:
        """
        Query BM25 index for collection.
        Returns list of tuples: (chunk_id, score, rank).
        """
        if collection_id in ("all", "*"):
            if self.storage_dir.exists():
                for sub in self.storage_dir.iterdir():
                    if sub.is_dir() and sub.name not in self._retrievers:
                        self.load_index(sub.name)
            all_scored = []
            for col in list(self._retrievers.keys()):
                res = self.query(col, query, top_k, source_type)
                all_scored.extend(res)
            all_scored.sort(key=lambda x: x[1], reverse=True)
            return [(d, s, r) for r, (d, s, _) in enumerate(all_scored[:top_k], start=1)]

        if collection_id not in self._retrievers:
            if not self.load_index(collection_id):
                if collection_id == "default" and self.storage_dir.exists():
                    dirs = [d for d in self.storage_dir.iterdir() if d.is_dir()]
                    if dirs:
                        return self.query("all", query, top_k, source_type)
                return []

        retriever = self._retrievers[collection_id]
        tokens = tokenize_code(query)

        results, scores = retriever.retrieve([tokens], k=min(top_k, len(self._doc_ids[collection_id])))

        scored_candidates: List[Tuple[str, float, int]] = []
        for rank, (doc_id, score) in enumerate(zip(results[0], scores[0]), start=1):
            if isinstance(doc_id, dict):
                clean_id = str(doc_id.get("text", ""))
            else:
                clean_id = str(doc_id)
            scored_candidates.append((clean_id, float(score), rank))

        return scored_candidates

    def delete_collection(self, collection_id: str):
        if collection_id in self._retrievers:
            del self._retrievers[collection_id]
        if collection_id in self._doc_ids:
            del self._doc_ids[collection_id]
        col_dir = self._get_collection_dir(collection_id)
        shutil.rmtree(col_dir, ignore_errors=True)
