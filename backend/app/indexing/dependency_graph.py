import logging
import os
import re
import sqlite3
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple
import networkx as nx
from app.models.chunk import Chunk

logger = logging.getLogger("rag_assistant.depgraph")

DB_PATH = Path("data/dependency_graph.db")


class DependencyGraphStore:
    """
    SQLite + NetworkX powered code dependency graph.
    Extracts imports, calls, and type references, enabling 1-hop contextual retrieval expansion.
    """

    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_sqlite()
        self.graphs: Dict[str, nx.DiGraph] = {}

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_sqlite(self) -> None:
        with self._get_connection() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS graph_nodes (
                    node_id TEXT PRIMARY KEY,
                    collection_id TEXT,
                    filepath TEXT,
                    symbol_name TEXT,
                    symbol_type TEXT,
                    chunk_id TEXT
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS graph_edges (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    collection_id TEXT,
                    source_node TEXT,
                    target_symbol TEXT,
                    edge_type TEXT
                )
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_nodes_col ON graph_nodes(collection_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_edges_col ON graph_edges(collection_id)")
            conn.commit()

    def get_graph(self, collection_id: str) -> nx.DiGraph:
        if collection_id in self.graphs:
            return self.graphs[collection_id]

        g = nx.DiGraph()
        with self._get_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT node_id, filepath, symbol_name, symbol_type, chunk_id FROM graph_nodes WHERE collection_id = ?", (collection_id,))
            for row in cur.fetchall():
                g.add_node(
                    row["symbol_name"] or row["node_id"],
                    filepath=row["filepath"],
                    symbol_name=row["symbol_name"],
                    symbol_type=row["symbol_type"],
                    chunk_id=row["chunk_id"],
                )

            cur.execute("SELECT source_node, target_symbol, edge_type FROM graph_edges WHERE collection_id = ?", (collection_id,))
            for row in cur.fetchall():
                g.add_edge(row["source_node"], row["target_symbol"], edge_type=row["edge_type"])

        self.graphs[collection_id] = g
        return g

    def index_chunks(self, chunks: List[Chunk], collection_id: str) -> None:
        """Extract symbols and dependencies from code chunks and persist in SQLite + NetworkX."""
        nodes_to_insert = []
        edges_to_insert = []

        import_regex = re.compile(r"(?:from\s+([a-zA-Z0-9_\.]+)\s+import|import\s+([a-zA-Z0-9_\.]+)|require\(['\"]([^'\"]+)['\"]\))")
        call_regex = re.compile(r"([a-zA-Z0-9_]+)\s*\(")

        with self._get_connection() as conn:
            for c in chunks:
                if c.source_type != "code":
                    continue

                sym = c.symbol_name or os.path.basename(c.filepath or "file")
                node_id = f"{c.filepath}:{sym}:{c.start_line}"
                nodes_to_insert.append((
                    node_id,
                    collection_id,
                    c.filepath or "",
                    sym,
                    c.symbol_type or "symbol",
                    c.chunk_id,
                ))

                # Extract imports
                for match in import_regex.finditer(c.content):
                    target = match.group(1) or match.group(2) or match.group(3)
                    if target:
                        edges_to_insert.append((collection_id, sym, target.split(".")[-1], "import"))

                # Extract function calls
                for match in call_regex.finditer(c.content):
                    called_func = match.group(1)
                    if called_func != sym and called_func not in ("def", "function", "class", "if", "for", "while", "return"):
                        edges_to_insert.append((collection_id, sym, called_func, "call"))

            conn.executemany(
                "INSERT OR REPLACE INTO graph_nodes VALUES (?, ?, ?, ?, ?, ?)",
                nodes_to_insert,
            )
            conn.executemany(
                "INSERT INTO graph_edges (collection_id, source_node, target_symbol, edge_type) VALUES (?, ?, ?, ?)",
                edges_to_insert,
            )
            conn.commit()

        # Invalidate cached NetworkX graph for this collection
        self.graphs.pop(collection_id, None)

    def expand_hits(
        self,
        top_chunks: List[Chunk],
        all_candidate_chunks: Dict[str, Chunk],
        collection_id: str,
        max_hops: int = 1,
        max_expanded: int = 2,
    ) -> List[Chunk]:
        """
        Expand top hits by 1 hop along dependency graph.
        Returns newly found chunks labeled with dependency provenance.
        """
        g = self.get_graph(collection_id)
        if len(g.nodes) == 0:
            return []

        expanded_chunks: List[Chunk] = []
        seen_chunk_ids: Set[str] = {c.chunk_id for c in top_chunks}

        for chunk in top_chunks:
            sym = chunk.symbol_name
            if not sym or sym not in g:
                continue

            # 1-hop outgoing and incoming dependencies
            neighbors: Set[str] = set()
            for successor in g.successors(sym):
                neighbors.add(successor)
            for predecessor in g.predecessors(sym):
                neighbors.add(predecessor)

            for neighbor in neighbors:
                if len(expanded_chunks) >= max_expanded:
                    break

                node_data = g.nodes.get(neighbor)
                if not node_data:
                    continue

                target_chunk_id = node_data.get("chunk_id")
                if target_chunk_id and target_chunk_id not in seen_chunk_ids:
                    target_chunk = all_candidate_chunks.get(target_chunk_id)
                    if target_chunk:
                        # Copy chunk and label via dependency
                        exp_chunk = target_chunk.model_copy()
                        exp_chunk.symbol_type = f"via dependency ({sym} -> {neighbor})"
                        expanded_chunks.append(exp_chunk)
                        seen_chunk_ids.add(target_chunk_id)

        return expanded_chunks


dependency_graph_store = DependencyGraphStore()
