import json
import sqlite3
from pathlib import Path
from typing import Dict, List, Optional
from app.models.chunk import Chunk


PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "chunks.db"


class ChunkStore:
    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = db_path or DEFAULT_DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        with self._get_connection() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS chunks (
                    chunk_id TEXT PRIMARY KEY,
                    collection_id TEXT,
                    repository_id TEXT,
                    paper_id TEXT,
                    filename TEXT,
                    filepath TEXT,
                    payload_json TEXT
                )
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_chunks_collection ON chunks(collection_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_chunks_repository ON chunks(repository_id)")
            conn.commit()

    def save_chunks(self, chunks: List[Chunk]):
        if not chunks:
            return
        with self._get_connection() as conn:
            cursor = conn.cursor()
            for c in chunks:
                cursor.execute(
                    """
                    INSERT OR REPLACE INTO chunks (
                        chunk_id, collection_id, repository_id, paper_id, filename, filepath, payload_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        c.chunk_id,
                        c.collection_id,
                        c.repository_id or c.collection_id,
                        c.paper_id,
                        c.filename,
                        c.filepath,
                        json.dumps(c.model_dump()),
                    ),
                )
            conn.commit()

    def get_chunk(self, chunk_id: str) -> Optional[Chunk]:
        with self._get_connection() as conn:
            row = conn.execute("SELECT payload_json FROM chunks WHERE chunk_id = ?", (chunk_id,)).fetchone()
            if row:
                return Chunk(**json.loads(row["payload_json"]))
        return None

    def get_chunks(self, chunk_ids: List[str]) -> Dict[str, Chunk]:
        if not chunk_ids:
            return {}
        result: Dict[str, Chunk] = {}
        # Batch query in chunks of 500 to respect SQLite parameter limits
        with self._get_connection() as conn:
            for i in range(0, len(chunk_ids), 500):
                batch = chunk_ids[i : i + 500]
                placeholders = ",".join("?" for _ in batch)
                rows = conn.execute(
                    f"SELECT chunk_id, payload_json FROM chunks WHERE chunk_id IN ({placeholders})",
                    batch,
                ).fetchall()
                for row in rows:
                    try:
                        result[row["chunk_id"]] = Chunk(**json.loads(row["payload_json"]))
                    except Exception:
                        pass
        return result

    def get_collection_chunks(self, collection_id: str) -> List[Chunk]:
        with self._get_connection() as conn:
            rows = conn.execute(
                "SELECT payload_json FROM chunks WHERE collection_id = ? OR repository_id = ?",
                (collection_id, collection_id),
            ).fetchall()
            return [Chunk(**json.loads(r["payload_json"])) for r in rows]

    def get_all_chunks(self) -> List[Chunk]:
        with self._get_connection() as conn:
            rows = conn.execute("SELECT payload_json FROM chunks").fetchall()
            return [Chunk(**json.loads(r["payload_json"])) for r in rows]

    def count(self, collection_id: Optional[str] = None) -> int:
        with self._get_connection() as conn:
            if collection_id and collection_id not in ("all", "*"):
                row = conn.execute(
                    "SELECT COUNT(*) as cnt FROM chunks WHERE collection_id = ? OR repository_id = ?",
                    (collection_id, collection_id),
                ).fetchone()
            else:
                row = conn.execute("SELECT COUNT(*) as cnt FROM chunks").fetchone()
            return row["cnt"] if row else 0


# Shared singleton instance
chunk_store = ChunkStore()
