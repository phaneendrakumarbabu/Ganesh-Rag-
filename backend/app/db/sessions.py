import json
import logging
import sqlite3
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

logger = logging.getLogger("rag_assistant.sessions")

DB_PATH = Path("data/chat_sessions.db")


class ChatMessage(BaseModel):
    id: str
    session_id: str
    role: str  # "user" | "assistant" | "system"
    content: str
    citations: List[dict] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)
    created_at: str


class ChatSession(BaseModel):
    id: str
    title: str
    pinned: bool = False
    created_at: str
    updated_at: str
    message_count: int = 0


class SessionStore:
    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_sqlite()

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_sqlite(self) -> None:
        with self._get_connection() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    pinned INTEGER DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS messages (
                    id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    citations TEXT DEFAULT '[]',
                    metadata TEXT DEFAULT '{}',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
                )
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_msg_session ON messages(session_id)")
            conn.commit()

    def create_session(self, title: str = "New Research Chat") -> ChatSession:
        sid = f"sess_{uuid.uuid4().hex[:10]}"
        with self._get_connection() as conn:
            conn.execute(
                "INSERT INTO sessions (id, title, pinned, created_at, updated_at) VALUES (?, ?, 0, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)",
                (sid, title),
            )
            conn.commit()
        return self.get_session(sid)  # type: ignore

    def list_sessions(self) -> List[ChatSession]:
        with self._get_connection() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                SELECT s.id, s.title, s.pinned, s.created_at, s.updated_at,
                       COUNT(m.id) as message_count
                FROM sessions s
                LEFT JOIN messages m ON s.id = m.session_id
                GROUP BY s.id
                ORDER BY s.pinned DESC, s.updated_at DESC
                """
            )
            rows = cur.fetchall()
            return [
                ChatSession(
                    id=row["id"],
                    title=row["title"],
                    pinned=bool(row["pinned"]),
                    created_at=str(row["created_at"]),
                    updated_at=str(row["updated_at"]),
                    message_count=row["message_count"],
                )
                for row in rows
            ]

    def get_session(self, session_id: str) -> Optional[ChatSession]:
        with self._get_connection() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                SELECT s.id, s.title, s.pinned, s.created_at, s.updated_at,
                       COUNT(m.id) as message_count
                FROM sessions s
                LEFT JOIN messages m ON s.id = m.session_id
                WHERE s.id = ?
                GROUP BY s.id
                """,
                (session_id,),
            )
            row = cur.fetchone()
            if not row:
                return None
            return ChatSession(
                id=row["id"],
                title=row["title"],
                pinned=bool(row["pinned"]),
                created_at=str(row["created_at"]),
                updated_at=str(row["updated_at"]),
                message_count=row["message_count"],
            )

    def get_session_messages(self, session_id: str) -> List[ChatMessage]:
        with self._get_connection() as conn:
            cur = conn.cursor()
            cur.execute(
                "SELECT id, session_id, role, content, citations, metadata, created_at FROM messages WHERE session_id = ? ORDER BY created_at ASC",
                (session_id,),
            )
            messages = []
            for row in cur.fetchall():
                cits = json.loads(row["citations"]) if row["citations"] else []
                meta = json.loads(row["metadata"]) if row["metadata"] else {}
                messages.append(
                    ChatMessage(
                        id=row["id"],
                        session_id=row["session_id"],
                        role=row["role"],
                        content=row["content"],
                        citations=cits,
                        metadata=meta,
                        created_at=str(row["created_at"]),
                    )
                )
            return messages

    def update_session(self, session_id: str, title: Optional[str] = None, pinned: Optional[bool] = None) -> Optional[ChatSession]:
        with self._get_connection() as conn:
            cur = conn.cursor()
            updates = []
            params = []
            if title is not None:
                updates.append("title = ?")
                params.append(title.strip())
            if pinned is not None:
                updates.append("pinned = ?")
                params.append(1 if pinned else 0)
            if not updates:
                return self.get_session(session_id)

            updates.append("updated_at = CURRENT_TIMESTAMP")
            params.append(session_id)
            query = f"UPDATE sessions SET {', '.join(updates)} WHERE id = ?"
            cur.execute(query, params)
            conn.commit()
        return self.get_session(session_id)

    def delete_session(self, session_id: str) -> bool:
        with self._get_connection() as conn:
            cur = conn.cursor()
            cur.execute("DELETE FROM messages WHERE session_id = ?", (session_id,))
            cur.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
            conn.commit()
            return cur.rowcount > 0

    def add_message(
        self,
        session_id: str,
        role: str,
        content: str,
        citations: Optional[List[dict]] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> ChatMessage:
        mid = f"msg_{uuid.uuid4().hex[:10]}"
        cits_json = json.dumps(citations or [])
        meta_json = json.dumps(metadata or {})
        with self._get_connection() as conn:
            conn.execute(
                """
                INSERT INTO messages (id, session_id, role, content, citations, metadata, created_at)
                VALUES (?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                """,
                (mid, session_id, role, content, cits_json, meta_json),
            )
            # Update session's updated_at
            conn.execute("UPDATE sessions SET updated_at = CURRENT_TIMESTAMP WHERE id = ?", (session_id,))
            conn.commit()

            cur = conn.cursor()
            cur.execute("SELECT created_at FROM messages WHERE id = ?", (mid,))
            row = cur.fetchone()
            created_at = str(row["created_at"]) if row else ""

        return ChatMessage(
            id=mid,
            session_id=session_id,
            role=role,
            content=content,
            citations=citations or [],
            metadata=metadata or {},
            created_at=created_at,
        )


session_store = SessionStore()
