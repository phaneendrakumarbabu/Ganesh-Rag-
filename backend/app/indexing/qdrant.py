from typing import Dict, List, Optional, Tuple, Union
import uuid
from qdrant_client import QdrantClient
from qdrant_client.http import models as qmodels
from app.config import settings
from app.models.chunk import Chunk
from app.indexing.embeddings import Embedder


PHYSICAL_COLLECTION_NAME = "rag_chunks"


class QdrantIndex:
    def __init__(
        self,
        client: Optional[QdrantClient] = None,
        embedder: Optional[Embedder] = None,
        dimension: int = 1024,
        location: Optional[str] = None,
    ):
        if client:
            self.client = client
        elif location:
            self.client = QdrantClient(location=location)
        else:
            self.client = QdrantClient(url=settings.QDRANT_URL, api_key=settings.QDRANT_API_KEY or None)
        self.embedder = embedder
        if embedder and hasattr(embedder, "dimension"):
            self.dimension = getattr(embedder, "dimension")
        else:
            self.dimension = dimension
        self.collection_name = PHYSICAL_COLLECTION_NAME
        self._ensure_collection()

    def _ensure_collection(self):
        """Create physical collection if missing with HNSW and tenant payload indexes."""
        collections = self.client.get_collections().collections
        exists = any(c.name == self.collection_name for c in collections)

        if not exists:
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=qmodels.VectorParams(
                    size=self.dimension,
                    distance=qmodels.Distance.COSINE,
                ),
                hnsw_config=qmodels.HnswConfigDiff(
                    m=16,
                    ef_construct=128,
                ),
            )

            # Tenant payload index on collection_id according to §6
            self.client.create_payload_index(
                collection_name=self.collection_name,
                field_name="collection_id",
                field_schema=qmodels.PayloadSchemaType.KEYWORD,
            )
            # Keyword indexes on source_type, paper_id, repository_id
            self.client.create_payload_index(
                collection_name=self.collection_name,
                field_name="source_type",
                field_schema=qmodels.PayloadSchemaType.KEYWORD,
            )
            self.client.create_payload_index(
                collection_name=self.collection_name,
                field_name="paper_id",
                field_schema=qmodels.PayloadSchemaType.KEYWORD,
            )
            self.client.create_payload_index(
                collection_name=self.collection_name,
                field_name="repository_id",
                field_schema=qmodels.PayloadSchemaType.KEYWORD,
            )

    def _to_uuid(self, chunk_id: str) -> str:
        """Convert a 16-hex chunk_id to a valid UUIDv5 for Qdrant point IDs."""
        return str(uuid.uuid5(uuid.NAMESPACE_DNS, chunk_id))

    def upsert_chunks(
        self,
        collection_id: str,
        chunks: List[Chunk],
        batch_size: int = 256,
    ) -> int:
        """
        Idempotent batch upsert of chunks into Qdrant.
        Skips unchanged content_hash. Returns number of points actually upserted.
        """
        if not chunks:
            return 0

        # Filter chunks to matching collection_id
        valid_chunks = [c for c in chunks if c.collection_id == collection_id]
        if not valid_chunks:
            return 0

        # Fetch existing points to check content_hash (idempotency)
        point_ids = [self._to_uuid(c.chunk_id) for c in valid_chunks]
        existing_points = self.client.retrieve(
            collection_name=self.collection_name,
            ids=point_ids,
            with_payload=True,
            with_vectors=False,
        )
        existing_hashes = {p.id: p.payload.get("content_hash") for p in existing_points if p.payload}

        chunks_to_upsert: List[Chunk] = []
        for c in valid_chunks:
            pid = self._to_uuid(c.chunk_id)
            if pid in existing_hashes and existing_hashes[pid] == c.content_hash:
                # Content has not changed -> skip
                continue
            chunks_to_upsert.append(c)

        if not chunks_to_upsert:
            return 0

        # Embed in batches
        texts_to_embed = [c.embed_text for c in chunks_to_upsert]
        if self.embedder is None:
            raise ValueError("Embedder instance required for vector indexing.")

        vectors = self.embedder.embed_documents(texts_to_embed)

        points = []
        for c, vec in zip(chunks_to_upsert, vectors):
            points.append(
                qmodels.PointStruct(
                    id=self._to_uuid(c.chunk_id),
                    vector=vec,
                    payload=c.model_dump(),
                )
            )

        # Batch upsert
        for i in range(0, len(points), batch_size):
            batch = points[i : i + batch_size]
            self.client.upsert(
                collection_name=self.collection_name,
                points=batch,
            )

        return len(points)

    def search(
        self,
        collection_id: str,
        query: str,
        top_k: int = 50,
        source_types: Optional[List[str]] = None,
        cross_collection_ids: Optional[List[str]] = None,
    ) -> List[Tuple[Chunk, float, int]]:
        """
        Search dense vectors with mandatory tenant isolation filter.
        Returns list of (Chunk, score, rank).
        """
        if self.embedder is None:
            raise ValueError("Embedder instance required for search.")

        query_vector = self.embedder.embed_query(query)

        # Mandatory collection_id filter (§6) unless searching all collections
        should_filters = []
        if collection_id not in ("all", "*"):
            target_collections = cross_collection_ids or [collection_id]
            should_filters = [
                qmodels.FieldCondition(
                    key="collection_id",
                    match=qmodels.MatchValue(value=col),
                )
                for col in target_collections
            ]

        must_filters = []
        if source_types:
            must_filters.append(
                qmodels.Filter(
                    should=[
                        qmodels.FieldCondition(
                            key="source_type",
                            match=qmodels.MatchValue(value=st),
                        )
                        for st in source_types
                    ]
                )
            )

        query_filter = qmodels.Filter(
            should=should_filters,
            must=must_filters if must_filters else None,
        )

        response = self.client.query_points(
            collection_name=self.collection_name,
            query=query_vector,
            query_filter=query_filter,
            limit=top_k,
            search_params=qmodels.SearchParams(hnsw_ef=128),
        )

        results: List[Tuple[Chunk, float, int]] = []
        for rank, hit in enumerate(response.points, start=1):
            if hit.payload:
                chunk = Chunk(**hit.payload)
                results.append((chunk, float(hit.score), rank))

        return results

    def delete_chunks(self, collection_id: str, chunk_ids: List[str]) -> None:
        """Remove specific chunks by chunk_id from Qdrant index."""
        if not chunk_ids:
            return
        point_ids = [self._to_uuid(cid) for cid in chunk_ids]
        try:
            self.client.delete(
                collection_name=self.collection_name,
                points_selector=qmodels.PointIdsList(points=point_ids),
            )
        except Exception as e:
            logger.warning("Failed deleting points %s from Qdrant: %s", point_ids[:5], e)

    def delete_collection_chunks(self, collection_id: str):
        """Remove all chunks associated with a specific tenant collection."""
        self.client.delete(
            collection_name=self.collection_name,
            points_selector=qmodels.FilterSelector(
                filter=qmodels.Filter(
                    must=[
                        qmodels.FieldCondition(
                            key="collection_id",
                            match=qmodels.MatchValue(value=collection_id),
                        )
                    ]
                )
            ),
        )
