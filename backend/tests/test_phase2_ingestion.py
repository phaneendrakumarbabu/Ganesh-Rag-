import os
import shutil
import tempfile
from pathlib import Path
import pytest
from app.indexing.dependency_graph import DependencyGraphStore
from app.ingestion.incremental_sync import IncrementalSyncManager
from app.ingestion.language_parser import (
    CppParser,
    GoParser,
    JavaParser,
    MultiLanguageParser,
    RustParser,
)
from app.models.chunk import Chunk


def test_multi_language_parser_go():
    parser = GoParser()
    code = """package main

import "fmt"

// CalculateSum computes the addition of two integers
func CalculateSum(a int, b int) int {
    return a + b
}

type ServerConfig struct {
    Port int
}
"""
    chunks = parser.parse_code(code, "server.go", "col_test")
    assert len(chunks) >= 1
    symbols = [c.symbol_name for c in chunks if c.symbol_name]
    assert any("CalculateSum" in s or "ServerConfig" in s for s in symbols)


def test_multi_language_parser_rust():
    parser = RustParser()
    code = """pub struct VectorEngine {
    dimensions: usize,
}

impl VectorEngine {
    pub fn new(dim: usize) -> Self {
        Self { dimensions: dim }
    }
}
"""
    chunks = parser.parse_code(code, "engine.rs", "col_test")
    assert len(chunks) >= 1
    assert any("VectorEngine" in (c.symbol_name or "") for c in chunks)


def test_multi_language_parser_java():
    parser = JavaParser()
    code = """package com.example;

public class MathUtils {
    public int multiply(int x, int y) {
        return x * y;
    }
}
"""
    chunks = parser.parse_code(code, "MathUtils.java", "col_test")
    assert len(chunks) >= 1
    assert any("MathUtils" in (c.symbol_name or "") for c in chunks)


def test_multi_language_parser_cpp():
    parser = CppParser()
    code = """#include <iostream>

class TensorNode {
public:
    void forward() {
        std::cout << "forward" << std::endl;
    }
};
"""
    chunks = parser.parse_code(code, "tensor.cpp", "col_test")
    assert len(chunks) >= 1
    assert any("TensorNode" in (c.symbol_name or "") for c in chunks)


def test_dependency_graph_store_and_expansion(tmp_path):
    db_file = tmp_path / "test_depgraph.db"
    store = DependencyGraphStore(db_path=db_file)

    chunk_a = Chunk.create(
        source_type="code",
        collection_id="col_dep",
        filepath="pkg/auth.py",
        filename="auth.py",
        symbol_name="login_user",
        symbol_type="function",
        start_line=1,
        end_line=10,
        content="from pkg.db import fetch_user\n\ndef login_user():\n    return fetch_user()",
    )

    chunk_b = Chunk.create(
        source_type="code",
        collection_id="col_dep",
        filepath="pkg/db.py",
        filename="db.py",
        symbol_name="fetch_user",
        symbol_type="function",
        start_line=1,
        end_line=10,
        content="def fetch_user():\n    return 'user_alice'",
    )

    store.index_chunks([chunk_a, chunk_b], "col_dep")
    g = store.get_graph("col_dep")
    assert "login_user" in g.nodes
    assert "fetch_user" in g.nodes

    # Test 1-hop expansion
    candidates = {chunk_a.chunk_id: chunk_a, chunk_b.chunk_id: chunk_b}
    expanded = store.expand_hits([chunk_a], candidates, "col_dep", max_hops=1)
    assert len(expanded) == 1
    assert expanded[0].chunk_id == chunk_b.chunk_id
    assert "via dependency" in expanded[0].symbol_type


@pytest.mark.asyncio
async def test_incremental_sync_hashing_and_lifecycle(tmp_path):
    sync_db = tmp_path / "sync.db"
    manager = IncrementalSyncManager(db_path=sync_db)

    test_folder = tmp_path / "my_project"
    test_folder.mkdir()
    f1 = test_folder / "main.py"
    f1.write_text("def hello(): return 'world'")

    events = []
    async for ev in manager.sync_folder(str(test_folder), "col_sync"):
        events.append(ev)

    assert len(events) >= 2
    # Verify file stored in DB
    indexed = manager.get_indexed_files("col_sync")
    assert "main.py" in indexed
