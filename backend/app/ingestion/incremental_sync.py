import asyncio
import hashlib
import json
import logging
import os
import sqlite3
import subprocess
from pathlib import Path
from typing import AsyncGenerator, Dict, List, Optional, Set, Tuple
from pydantic import BaseModel
from app.indexing.bm25 import BM25Index
from app.indexing.dependency_graph import dependency_graph_store
from app.indexing.qdrant import QdrantIndex
from app.ingestion.language_parser import multi_language_parser
from app.ingestion.markdown_parser import MarkdownParser
from app.ingestion.openapi_parser import OpenAPIParser
from app.ingestion.repository_scanner import EXTENSION_TO_LANGUAGE, IGNORED_DIRECTORIES, IGNORED_FILES
from app.models.chunk import Chunk

logger = logging.getLogger("rag_assistant.sync")

SYNC_DB_PATH = Path("data/file_sync.db")


class SyncSummary(BaseModel):
    collection_id: str
    synced_files: int = 0
    skipped_files: int = 0
    deleted_files: int = 0
    total_chunks_indexed: int = 0
    message: str = ""


class IncrementalSyncManager:
    """
    Incremental repository synchronizer with sha256 file hashing and Git diff awareness.
    Indexes only added/modified files and purges deleted vectors from Qdrant and dependency graphs.
    """

    def __init__(self, db_path: Path = SYNC_DB_PATH):
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_sqlite()
        self.active_sync_tasks: Dict[str, asyncio.Task] = {}
        self.sync_progress: Dict[str, dict] = {}

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_sqlite(self) -> None:
        with self._get_connection() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS file_sync_hashes (
                    collection_id TEXT,
                    file_path TEXT,
                    sha256_hash TEXT,
                    chunk_ids TEXT,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (collection_id, file_path)
                )
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_sync_col ON file_sync_hashes(collection_id)")
            conn.commit()

    @staticmethod
    def compute_sha256(file_path: Path) -> str:
        hasher = hashlib.sha256()
        with open(file_path, "rb") as f:
            while chunk := f.read(65536):
                hasher.update(chunk)
        return hasher.hexdigest()

    def get_indexed_files(self, collection_id: str) -> Dict[str, Tuple[str, List[str]]]:
        """Returns map of {rel_path: (sha256_hash, [chunk_ids])} for collection."""
        with self._get_connection() as conn:
            cur = conn.cursor()
            cur.execute(
                "SELECT file_path, sha256_hash, chunk_ids FROM file_sync_hashes WHERE collection_id = ?",
                (collection_id,),
            )
            res = {}
            for row in cur.fetchall():
                c_ids = json.loads(row["chunk_ids"]) if row["chunk_ids"] else []
                res[row["file_path"]] = (row["sha256_hash"], c_ids)
            return res

    def get_git_diff_changes(self, repo_dir: Path, base_sha: str) -> Optional[Tuple[Set[str], Set[str], Set[str]]]:
        """Runs git diff <base_sha>..HEAD --name-status to extract modified, added, deleted files."""
        try:
            cmd = ["git", "diff", f"{base_sha}..HEAD", "--name-status"]
            result = subprocess.run(cmd, cwd=str(repo_dir), capture_output=True, text=True, check=True)
            added: Set[str] = set()
            modified: Set[str] = set()
            deleted: Set[str] = set()
            for line in result.stdout.strip().splitlines():
                parts = line.strip().split(None, 1)
                if len(parts) == 2:
                    status, path = parts[0], parts[1].replace("\\", "/")
                    if status == "A":
                        added.add(path)
                    elif status == "M":
                        modified.add(path)
                    elif status == "D":
                        deleted.add(path)
            return added, modified, deleted
        except Exception as e:
            logger.warning("Git diff inspection failed: %s, falling back to full hash scan", e)
            return None

    async def sync_folder(
        self,
        folder_path: str,
        collection_id: str,
        git_base_sha: Optional[str] = None,
    ) -> AsyncGenerator[str, None]:
        """
        Synchronizes target folder with collection. Yields SSE event strings.
        """
        base_dir = Path(folder_path)
        if not base_dir.exists() or not base_dir.is_dir():
            err = {"status": "error", "message": f"Directory not found: {folder_path}"}
            yield f"data: {json.dumps(err)}\n\n"
            return

        yield f"data: {json.dumps({'status': 'scanning', 'message': f'Scanning files in {folder_path}...'})}\n\n"
        await asyncio.sleep(0.01)

        db_files = self.get_indexed_files(collection_id)
        current_files: Dict[str, str] = {}  # {rel_str: sha}

        # Check git diff if requested
        git_diff = None
        if git_base_sha and (base_dir / ".git").exists():
            git_diff = self.get_git_diff_changes(base_dir, git_base_sha)

        # Scan existing files
        for root, dirs, files in os.walk(base_dir):
            dirs[:] = [d for d in dirs if d not in IGNORED_DIRECTORIES]
            for file_name in files:
                if file_name in IGNORED_FILES:
                    continue
                ext = os.path.splitext(file_name)[1].lower()
                if ext not in EXTENSION_TO_LANGUAGE:
                    continue

                full_p = Path(root) / file_name
                try:
                    rel_p = full_p.relative_to(base_dir).as_posix()
                    sha = self.compute_sha256(full_p)
                    current_files[rel_p] = sha
                except Exception as e:
                    logger.debug("Failed reading file %s: %s", full_p, e)

        # Classify changes
        added_files: List[str] = []
        modified_files: List[str] = []
        skipped_files: List[str] = []
        deleted_files: List[str] = []

        if git_diff:
            diff_added, diff_mod, diff_del = git_diff
            for f in diff_added:
                if f in current_files:
                    added_files.append(f)
            for f in diff_mod:
                if f in current_files:
                    modified_files.append(f)
            for f in diff_del:
                if f in db_files:
                    deleted_files.append(f)
            for f in current_files:
                if f not in added_files and f not in modified_files:
                    skipped_files.append(f)
        else:
            for rel_p, sha in current_files.items():
                if rel_p not in db_files:
                    added_files.append(rel_p)
                elif db_files[rel_p][0] != sha:
                    modified_files.append(rel_p)
                else:
                    skipped_files.append(rel_p)

            for rel_p in db_files:
                if rel_p not in current_files:
                    deleted_files.append(rel_p)

        total_actions = len(added_files) + len(modified_files) + len(deleted_files)
        yield f"data: {json.dumps({'status': 'planning', 'added': len(added_files), 'modified': len(modified_files), 'deleted': len(deleted_files), 'skipped': len(skipped_files)})}\n\n"

        # Initialize indices
        from app.api.query import get_retrieval_pipeline
        pipeline = get_retrieval_pipeline()
        md_parser = MarkdownParser()
        oa_parser = OpenAPIParser()

        # Handle deletions & modified (remove old chunks from vector index)
        chunks_to_delete: List[str] = []
        for rel_p in deleted_files + modified_files:
            if rel_p in db_files:
                chunks_to_delete.extend(db_files[rel_p][1])

        if chunks_to_delete:
            try:
                pipeline.qdrant_index.delete_chunks(collection_id, chunks_to_delete)
            except Exception as e:
                logger.warning("Could not delete previous chunks from Qdrant: %s", e)

        # Remove deleted entries from DB
        with self._get_connection() as conn:
            for rel_p in deleted_files:
                conn.execute(
                    "DELETE FROM file_sync_hashes WHERE collection_id = ? AND file_path = ?",
                    (collection_id, rel_p),
                )
            conn.commit()

        # Process Added & Modified files
        files_to_index = added_files + modified_files
        all_new_chunks: List[Chunk] = []
        processed_count = 0

        for rel_p in files_to_index:
            full_path = base_dir / rel_p
            try:
                with open(full_path, "r", encoding="utf-8", errors="replace") as f:
                    content = f.read()

                ext = os.path.splitext(rel_p)[1].lower()
                lang = EXTENSION_TO_LANGUAGE.get(ext, "unknown")

                if lang == "markdown":
                    file_chunks = md_parser.parse_markdown(content, rel_p, collection_id)
                elif lang in ("json", "yaml") and ("openapi" in rel_p.lower() or "swagger" in rel_p.lower() or "paths:" in content or '"paths"' in content):
                    file_chunks = oa_parser.parse_openapi(content, rel_p, collection_id)
                else:
                    file_chunks = multi_language_parser.parse_code(
                        code=content,
                        filepath=rel_p,
                        collection_id=collection_id,
                        language=lang,
                    )

                new_chunk_ids = [c.chunk_id for c in file_chunks]
                all_new_chunks.extend(file_chunks)

                # Update SQLite sync record
                sha = current_files.get(rel_p, "")
                with self._get_connection() as conn:
                    conn.execute(
                        """
                        INSERT OR REPLACE INTO file_sync_hashes (collection_id, file_path, sha256_hash, chunk_ids, updated_at)
                        VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
                        """,
                        (collection_id, rel_p, sha, json.dumps(new_chunk_ids)),
                    )
                    conn.commit()

            except Exception as e:
                logger.error("Failed indexing file %s: %s", rel_p, e)

            processed_count += 1
            progress_pct = int((processed_count / max(total_actions, 1)) * 100)
            yield f"data: {json.dumps({'status': 'indexing', 'file': rel_p, 'progress': progress_pct, 'processed': processed_count, 'total': len(files_to_index)})}\n\n"
            await asyncio.sleep(0.01)

        # Index new chunks into Qdrant, BM25, and Dependency Graph
        if all_new_chunks:
            pipeline.qdrant_index.upsert_chunks(collection_id, all_new_chunks)
            pipeline.bm25_index.build_index(collection_id, all_new_chunks)
            dependency_graph_store.index_chunks(all_new_chunks, collection_id)

        synced_count = len(added_files) + len(modified_files)
        summary = SyncSummary(
            collection_id=collection_id,
            synced_files=synced_count,
            skipped_files=len(skipped_files),
            deleted_files=len(deleted_files),
            total_chunks_indexed=len(all_new_chunks),
            message=f"Synced {synced_count} files, skipped {len(skipped_files)}, removed {len(deleted_files)} files.",
        )
        self.sync_progress[collection_id] = summary.model_dump()

        yield f"data: {json.dumps({'status': 'completed', **summary.model_dump()})}\n\n"


incremental_sync_manager = IncrementalSyncManager()
