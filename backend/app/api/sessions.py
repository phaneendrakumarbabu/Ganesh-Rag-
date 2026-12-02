import re
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, HTTPException, Query, Response
from pydantic import BaseModel
from app.db.sessions import ChatMessage, ChatSession, session_store

router = APIRouter(prefix="/sessions", tags=["Sessions"])


class CreateSessionRequest(BaseModel):
    title: Optional[str] = "New Research Chat"


class UpdateSessionRequest(BaseModel):
    title: Optional[str] = None
    pinned: Optional[bool] = None


class AddMessageRequest(BaseModel):
    role: str  # "user" | "assistant"
    content: str
    citations: Optional[List[dict]] = None
    trace: Optional[Dict[str, Any]] = None
    contexts: Optional[List[dict]] = None
    metadata: Optional[Dict[str, Any]] = None


class SessionDetailResponse(BaseModel):
    session: ChatSession
    messages: List[ChatMessage]


@router.get("", response_model=List[ChatSession])
async def list_sessions():
    return session_store.list_sessions()


@router.post("", response_model=ChatSession)
async def create_session(req: CreateSessionRequest):
    return session_store.create_session(title=req.title or "New Research Chat")


@router.get("/{session_id}", response_model=SessionDetailResponse)
async def get_session(session_id: str):
    sess = session_store.get_session(session_id)
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found")
    messages = session_store.get_session_messages(session_id)
    return SessionDetailResponse(session=sess, messages=messages)


@router.patch("/{session_id}", response_model=ChatSession)
async def update_session(session_id: str, req: UpdateSessionRequest):
    sess = session_store.update_session(session_id, title=req.title, pinned=req.pinned)
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found")
    return sess


@router.delete("/{session_id}")
async def delete_session(session_id: str):
    deleted = session_store.delete_session(session_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Session not found")
    return {"status": "deleted", "session_id": session_id}


@router.post("/{session_id}/messages", response_model=ChatMessage)
async def add_session_message(session_id: str, req: AddMessageRequest):
    sess = session_store.get_session(session_id)
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found")
    meta = dict(req.metadata or {})
    if req.trace:
        meta["trace"] = req.trace
    if req.contexts:
        meta["contexts"] = req.contexts
    return session_store.add_message(
        session_id=session_id,
        role=req.role,
        content=req.content,
        citations=req.citations,
        metadata=meta,
    )


@router.get("/{session_id}/export")
async def export_session(
    session_id: str,
    format: str = Query("markdown", pattern="^(markdown|latex|json|pdf)$"),
):
    """
    Export chat session to Markdown, LaTeX (citations as footnotes), or JSON (§4).
    """
    sess = session_store.get_session(session_id)
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found")

    messages = session_store.get_session_messages(session_id)

    if format == "json":
        return {
            "session": sess.model_dump(),
            "messages": [m.model_dump() for m in messages],
        }

    if format == "markdown":
        lines = [
            f"# {sess.title}",
            f"*Exported from RAG Assistant on {sess.updated_at}*",
            "\n---\n",
        ]
        citation_set = []
        for m in messages:
            role_header = "### 🧑 User" if m.role == "user" else "### 🤖 Assistant"
            lines.append(f"{role_header}\n\n{m.content}\n")
            if m.citations:
                for c in m.citations:
                    tag = c.get("tag", "")
                    if tag and tag not in citation_set:
                        citation_set.append(tag)

        if citation_set:
            lines.append("\n## References & Citations\n")
            for i, c in enumerate(citation_set, 1):
                lines.append(f"{i}. `{c}`")

        content = "\n".join(lines)
        return Response(
            content=content,
            media_type="text/markdown",
            headers={"Content-Disposition": f"attachment; filename={session_id}.md"},
        )

    if format == "latex" or format == "pdf":
        latex_lines = [
            r"\documentclass{article}",
            r"\usepackage[utf8]{inputenc}",
            r"\usepackage{hyperref}",
            r"\usepackage{listings}",
            r"\usepackage{xcolor}",
            f"\\title{{{sess.title}}}",
            r"\author{RAG Technical Documentation Assistant}",
            r"\date{\today}",
            r"\begin{document}",
            r"\maketitle",
            r"\section*{Research Discussion}",
        ]

        for m in messages:
            escaped_text = (
                m.content.replace("\\", "\\textbackslash{}")
                .replace("_", "\\_")
                .replace("%", "\\%")
                .replace("$", "\\$")
                .replace("#", "\\#")
                .replace("&", "\\&")
            )
            # Convert [Source: ...] to \footnote{...}
            escaped_text = re.sub(
                r"\[Source:\s*([^\]]+)\]",
                r"\\footnote{Source: \1}",
                escaped_text,
            )
            role_label = "User" if m.role == "user" else "Assistant"
            latex_lines.append(f"\\paragraph{{{role_label}:}} {escaped_text}\n")

        latex_lines.append(r"\end{document}")
        content = "\n".join(latex_lines)
        return Response(
            content=content,
            media_type="application/x-latex",
            headers={"Content-Disposition": f"attachment; filename={session_id}.tex"},
        )
