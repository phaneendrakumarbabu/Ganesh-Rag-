import os
import uuid
import shutil
from pathlib import Path
from typing import Dict, List, Optional
from fastapi import APIRouter, Depends, File, Form, UploadFile, HTTPException, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from app.config import settings
from app.api.deps import Principal, get_principal, rate_limit_ingest
from app.ingestion.repository_scanner import RepositoryScanner
from app.ingestion.tree_sitter_parser import TreeSitterParser
from app.ingestion.openapi_parser import OpenAPIParser
from app.ingestion.markdown_parser import MarkdownParser
from app.ingestion.pdf_parser import PDFParser
from app.indexing.qdrant import QdrantIndex
from app.indexing.bm25 import BM25Index
from app.models.chunk import Chunk

import json

router = APIRouter(tags=["Ingestion"])

# Persisted storage paths for repositories and papers registry
REPOS_PATH = Path("data/repositories.json")
PAPERS_PATH = Path("data/papers.json")

def _load_persisted_dict(path: Path) -> Dict[str, dict]:
    if path.exists():
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}

def _save_persisted_dict(path: Path, data: Dict[str, dict]):
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
    except Exception:
        pass

# Initialize registry with persistent file or discovered bm25 indexes
_jobs: Dict[str, dict] = {}
_repositories: Dict[str, dict] = _load_persisted_dict(REPOS_PATH)
_papers: Dict[str, dict] = _load_persisted_dict(PAPERS_PATH)
_chunk_store: Dict[str, Chunk] = {}

# Auto-discover any collections stored in data/bm25
bm25_dir = Path("data/bm25")
if bm25_dir.exists():
    for sub in bm25_dir.iterdir():
        if sub.is_dir() and sub.name not in _repositories and not sub.name.endswith(".pdf"):
            _repositories[sub.name] = {
                "repository_id": sub.name,
                "filename": f"{sub.name}.zip",
                "total_chunks": 0,
                "owner": "system",
            }
        elif sub.is_dir() and sub.name.endswith(".pdf") and sub.name not in _papers:
            _papers[sub.name] = {
                "paper_id": sub.name,
                "collection_id": sub.name,
                "title": sub.name,
                "authors": ["Document Author"],
                "year": 2024,
                "total_pages": 1,
                "total_chunks": 0,
            }



class IngestJobResponse(BaseModel):
    job_id: str
    collection_id: str
    status: str
    total_chunks: int = 0
    message: str


@router.post("/ingest", response_model=IngestJobResponse)
async def ingest_repository(
    file: UploadFile = File(...),
    collection_id: Optional[str] = Form(None),
    principal: Principal = Depends(get_principal),
    _rate_ok: bool = Depends(rate_limit_ingest),
):
    """POST /api/ingest: Safe extraction and AST indexing of repository ZIP archive (§5a, §9, §14)."""
    # 1. Magic bytes validation (§14)
    header = await file.read(4)
    await file.seek(0)
    if header not in (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid file format: upload does not contain valid ZIP magic bytes.",
        )

    # 2. Upload size enforcement (§14)
    if file.size and file.size > settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Upload exceeds maximum allowable size of {settings.MAX_UPLOAD_SIZE_MB} MB.",
        )

    col_id = collection_id or f"repo_{uuid.uuid4().hex[:8]}"
    job_id = f"job_{uuid.uuid4().hex[:8]}"

    # Save uploaded file temporarily
    temp_zip = Path(f"data/uploads/{job_id}_{file.filename}")
    temp_zip.parent.mkdir(parents=True, exist_ok=True)
    extracted_dir = None

    try:
        with open(temp_zip, "wb") as f:
            shutil.copyfileobj(file.file, f)

        scanner = RepositoryScanner()
        extracted_dir = scanner.safe_extract_zip(temp_zip)

        from app.ingestion.language_parser import multi_language_parser
        from app.indexing.dependency_graph import dependency_graph_store
        oa_parser = OpenAPIParser()
        md_parser = MarkdownParser()

        all_chunks: List[Chunk] = []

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
                c.source_path = file.filename
                all_chunks.append(c)
                _chunk_store[c.chunk_id] = c

        # Index chunks into Qdrant vector index, BM25 index, Dependency Graph, and SQLite chunk store
        from app.api.query import get_retrieval_pipeline
        from app.indexing.chunk_store import chunk_store
        pipeline = get_retrieval_pipeline()
        pipeline.qdrant_index.upsert_chunks(col_id, all_chunks)
        pipeline.bm25_index.build_index(col_id, all_chunks)
        chunk_store.save_chunks(all_chunks)
        dependency_graph_store.index_chunks(all_chunks, col_id)

        # Clean extracted directory
        shutil.rmtree(extracted_dir, ignore_errors=True)

        _repositories[col_id] = {
            "repository_id": col_id,
            "filename": file.filename,
            "total_chunks": len(all_chunks),
            "owner": principal.user_id,
        }
        _save_persisted_dict(REPOS_PATH, _repositories)

        return IngestJobResponse(
            job_id=job_id,
            collection_id=col_id,
            status="completed",
            total_chunks=len(all_chunks),
            message=f"Indexed {len(all_chunks)} chunks from {file.filename}",
        )

    finally:
        if extracted_dir and Path(extracted_dir).exists():
            shutil.rmtree(extracted_dir, ignore_errors=True)
        if temp_zip.exists():
            temp_zip.unlink(missing_ok=True)


@router.post("/ingest/paper", response_model=IngestJobResponse)
@router.post("/ingest/research-paper", response_model=IngestJobResponse)
async def ingest_research_paper(
    file: UploadFile = File(...),
    collection_id: Optional[str] = Form(None),
    principal: Principal = Depends(get_principal),
    _rate_ok: bool = Depends(rate_limit_ingest),
):
    """POST /api/ingest/paper: PDF structure parsing and chunking (§5b, §9, §14)."""
    # 1. Magic bytes validation (§14)
    header = await file.read(4)
    await file.seek(0)
    if header != b"%PDF":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid file format: upload does not contain valid PDF magic bytes.",
        )

    # 2. Upload size check
    if file.size and file.size > settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Upload exceeds maximum allowable size of {settings.MAX_UPLOAD_SIZE_MB} MB.",
        )

    col_id = collection_id or f"paper_{uuid.uuid4().hex[:8]}"
    job_id = f"job_{uuid.uuid4().hex[:8]}"

    temp_pdf = Path(f"data/uploads/{job_id}_{file.filename}")
    temp_pdf.parent.mkdir(parents=True, exist_ok=True)

    try:
        with open(temp_pdf, "wb") as f:
            shutil.copyfileobj(file.file, f)

        parser = PDFParser()
        metadata, chunks = parser.parse_pdf(temp_pdf, col_id, file.filename)

        for c in chunks:
            c.source_path = file.filename
            _chunk_store[c.chunk_id] = c

        # Index chunks into Qdrant vector index, BM25 index, and SQLite chunk store
        from app.api.query import get_retrieval_pipeline
        from app.indexing.chunk_store import chunk_store
        pipeline = get_retrieval_pipeline()
        pipeline.qdrant_index.upsert_chunks(col_id, chunks)
        pipeline.bm25_index.build_index(col_id, chunks)
        chunk_store.save_chunks(chunks)

        _papers[file.filename] = {
            "paper_id": file.filename,
            "collection_id": col_id,
            "title": metadata["title"],
            "authors": metadata["authors"],
            "year": metadata["year"],
            "total_pages": metadata["total_pages"],
            "total_chunks": len(chunks),
        }
        _save_persisted_dict(PAPERS_PATH, _papers)

        return IngestJobResponse(
            job_id=job_id,
            collection_id=col_id,
            status="completed",
            total_chunks=len(chunks),
            message=f"Indexed {len(chunks)} chunks from paper: {metadata['title']}",
        )

    finally:
        if temp_pdf.exists():
            temp_pdf.unlink(missing_ok=True)


@router.get("/repositories")
async def list_repositories():
    return list(_repositories.values())


@router.get("/papers")
async def list_papers():
    return list(_papers.values())


@router.get("/chunks/{chunk_id}")
async def get_chunk(chunk_id: str):
    if chunk_id in _chunk_store:
        return _chunk_store[chunk_id]
    raise HTTPException(status_code=404, detail="Chunk not found")


class FolderSyncRequest(BaseModel):
    folder_path: str
    collection_id: str
    git_base_sha: Optional[str] = None


@router.post("/ingest/sync")
async def sync_repository_folder(req: FolderSyncRequest):
    """
    POST /api/ingest/sync: Trigger incremental synchronization with SSE progress.
    Indexes only added/modified files and purges deleted vectors.
    """
    from fastapi.responses import StreamingResponse
    from app.ingestion.incremental_sync import incremental_sync_manager

    return StreamingResponse(
        incremental_sync_manager.sync_folder(
            folder_path=req.folder_path,
            collection_id=req.collection_id,
            git_base_sha=req.git_base_sha,
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/ingest/sync/status")
async def get_sync_status(collection_id: str):
    """GET /api/ingest/sync/status: Check latest sync status for collection."""
    from app.ingestion.incremental_sync import incremental_sync_manager
    if collection_id in incremental_sync_manager.sync_progress:
        return incremental_sync_manager.sync_progress[collection_id]
    return {"collection_id": collection_id, "status": "idle", "message": "No sync in progress"}
