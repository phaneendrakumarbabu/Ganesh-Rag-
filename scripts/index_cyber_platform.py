import os
import sys
from pathlib import Path
import shutil

# Add backend directory to sys.path
backend_path = Path(__file__).resolve().parent.parent / "backend"
sys.path.insert(0, str(backend_path))

from app.ingestion.repository_scanner import RepositoryScanner
from app.ingestion.openapi_parser import OpenAPIParser
from app.ingestion.markdown_parser import MarkdownParser
from app.ingestion.language_parser import multi_language_parser
from app.indexing.dependency_graph import dependency_graph_store
from app.indexing.chunk_store import chunk_store
from app.indexing.bm25 import BM25Index
from app.indexing.qdrant import QdrantIndex
from app.api.query import get_retrieval_pipeline
from app.models.chunk import Chunk
import json

def index_archive(zip_path_str: str, col_id: str):
    zip_path = Path(zip_path_str)
    if not zip_path.exists():
        print(f"Error: {zip_path} does not exist!")
        return

    print(f"Ingesting archive: {zip_path.name} into collection '{col_id}'...")
    scanner = RepositoryScanner()
    extracted_dir = scanner.safe_extract_zip(zip_path)

    oa_parser = OpenAPIParser()
    md_parser = MarkdownParser()
    all_chunks = []

    try:
        for rel_path, language, content in scanner.scan_directory(extracted_dir):
            rel_str = str(rel_path).replace("\\", "/")

            if language == "markdown":
                chunks = md_parser.parse_markdown(content, rel_str, col_id)
            elif language in ("json", "yaml") and ("openapi" in rel_str.lower() or "swagger" in rel_str.lower() or "paths:" in content or '"paths"' in content):
                chunks = oa_parser.parse_openapi(content, rel_str, col_id)
            elif language in ("python", "javascript", "typescript", "tsx", "jsx", "go", "rust", "java", "c", "cpp"):
                chunks = multi_language_parser.parse_code(content, rel_str, col_id, language=language)
            else:
                continue

            for c in chunks:
                c.repository_id = col_id
                c.source_path = zip_path.name
                all_chunks.append(c)

        print(f"Extracted {len(all_chunks)} chunks across files.")

        # Persist chunks into SQLite
        chunk_store.save_chunks(all_chunks)
        print(f"Saved {len(all_chunks)} chunks into SQLite (data/chunks.db).")

        # Build BM25 index
        bm25_index = BM25Index()
        bm25_index.build_index(col_id, all_chunks)
        print(f"Saved BM25 index to data/bm25/{col_id}.")

        # Build Dependency Graph
        dependency_graph_store.index_chunks(all_chunks, col_id)

        # Update data/repositories.json
        repos_path = Path("data/repositories.json")
        repos = {}
        if repos_path.exists():
            try:
                with open(repos_path, "r", encoding="utf-8") as f:
                    repos = json.load(f)
            except Exception:
                pass

        repos[col_id] = {
            "repository_id": col_id,
            "filename": zip_path.name,
            "total_chunks": len(all_chunks),
            "owner": "system",
        }
        with open(repos_path, "w", encoding="utf-8") as f:
            json.dump(repos, f, indent=2)
        print(f"Updated repositories.json registry for '{col_id}' with {len(all_chunks)} chunks.")

    finally:
        if extracted_dir and Path(extracted_dir).exists():
            shutil.rmtree(extracted_dir, ignore_errors=True)

if __name__ == "__main__":
    archive = r"D:\Cyber Awareness - Advanced Phishing Resistance Training Platform.zip"
    cid = "Cyber Awareness - Advanced Phishing Resistance Training Platform"
    index_archive(archive, cid)
