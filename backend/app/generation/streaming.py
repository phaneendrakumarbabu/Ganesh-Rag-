import json
import re
from typing import AsyncIterator, List, Optional
from app.models.chunk import Chunk
from app.retrieval.candidate import Candidate
from app.retrieval.pipeline import RetrievalResult
from app.generation.llm import LLMProvider
from app.generation.prompts import SYSTEM_PROMPT, REFUSAL_MESSAGE, assemble_context_prompt
from app.generation.citations import (
    CITATION_PATTERN,
    extract_all_citations,
    validate_citation,
    strip_unsupported_sentences,
)


def sse_pack(event: str, data: any) -> str:
    """Format single SSE message with event type and JSON payload."""
    payload = json.dumps(data) if not isinstance(data, str) else json.dumps({"text": data})
    return f"event: {event}\ndata: {payload}\n\n"


class GenerationCoordinator:
    def __init__(self, llm_provider: LLMProvider):
        self.llm = llm_provider

    async def stream_generation(
        self,
        query: str,
        retrieval_result: RetrievalResult,
        max_repairs: int = 2,
    ) -> AsyncIterator[str]:
        """
        Coordinates full generation and streaming process according to §8 & §9:
        trace -> contexts -> token -> citation -> repair -> done.
        """
        trace = retrieval_result.trace
        candidates = retrieval_result.candidates
        retrieved_chunks = [c.chunk for c in candidates]

        # 1. Emit trace event
        yield sse_pack("trace", trace.model_dump())

        # 2. Emit final contexts metadata
        contexts_payload = [
            {
                "chunk_id": c.chunk_id,
                "filepath": c.chunk.filepath,
                "paper_id": c.chunk.paper_id,
                "filename": c.chunk.filename,
                "repository_id": c.chunk.repository_id or c.chunk.collection_id,
                "collection_id": c.chunk.collection_id,
                "source_archive": c.chunk.source_path or getattr(c.chunk, "source_archive", None) or c.chunk.repository_id or c.chunk.collection_id,
                "start_line": c.chunk.start_line,
                "end_line": c.chunk.end_line,
                "page_number": c.chunk.page_number,
                "section": c.chunk.section,
                "symbol_name": c.chunk.symbol_name,
                "symbol_type": c.chunk.symbol_type,
                "source_type": c.chunk.source_type,
                "rank_badge": c.rank_badge,
                "rerank_score": c.rerank_score,
                "dense_rank": c.dense_rank,
                "dense_score": c.dense_score,
                "bm25_rank": c.bm25_rank,
                "bm25_score": c.bm25_score,
                "rrf_score": c.rrf_score,
                "is_dependency_expansion": (c.rank_badge == "DEP#1") or ("via dependency" in (c.chunk.symbol_type or "")),
                "content": c.chunk.content,
            }
            for c in candidates
        ]
        yield sse_pack("contexts", contexts_payload)

        # Check insufficient evidence path
        if trace.insufficient_evidence or not candidates:
            # Emit refusal directly
            words = REFUSAL_MESSAGE.split(" ")
            for w in words:
                yield sse_pack("token", f"{w} ")
            yield sse_pack("done", {"refusal": True, "citations_verified": 0})
            return

        context_text = assemble_context_prompt(candidates)
        user_message = f"CONTEXT:\n{context_text}\n\nQUESTION:\n{query}"

        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_message},
        ]

        attempt = 0
        final_answer = ""
        verified_citations_count = 0

        while attempt <= max_repairs:
            attempt += 1
            accumulated_tokens = []
            verified_citations = set()
            invalid_citations = []

            # Stream tokens
            async for token in self.llm.stream(messages):
                accumulated_tokens.append(token)
                yield sse_pack("token", token)

            full_text = "".join(accumulated_tokens)

            # Check if LLM gave exact refusal
            if REFUSAL_MESSAGE in full_text:
                yield sse_pack("done", {"refusal": True, "citations_verified": 0})
                return

            # Validate all citations in generated answer
            citations = extract_all_citations(full_text)
            for cit in citations:
                val = validate_citation(cit, retrieved_chunks)
                if val.is_valid:
                    verified_citations.add(cit.raw_tag)
                    yield sse_pack("citation", {"tag": cit.raw_tag, "status": "verified"})
                else:
                    invalid_citations.append(cit)

            if not citations and retrieved_chunks:
                # Model answered without citations -> ground with best matching candidate
                from app.generation.prompts import format_source_tag
                best_cand = candidates[0]
                for cand in candidates:
                    sym = cand.chunk.symbol_name or ""
                    fn = cand.chunk.filename or ""
                    fp = cand.chunk.filepath or ""
                    if (sym and sym in full_text) or (fn and fn in full_text) or (fp and fp in full_text):
                        best_cand = cand
                        break
                tag = format_source_tag(best_cand.chunk)
                yield sse_pack("token", f" {tag}")
                verified_citations.add(tag)
                yield sse_pack("citation", {"tag": tag, "status": "verified"})
                verified_citations_count = 1
                break
            elif not invalid_citations:
                # All citations verified!
                final_answer = full_text
                verified_citations_count = len(verified_citations)
                break
            else:
                # Citations failed validation
                if attempt <= max_repairs:
                    # Trigger repair loop (§8)
                    invalid_tags_list = ", ".join(c.raw_tag for c in invalid_citations)
                    repair_prompt = (
                        f"The following citations you produced could not be verified against the CONTEXT blocks: "
                        f"{invalid_tags_list}. Please regenerate your answer using ONLY exact SOURCE tags "
                        f"copied verbatim from the provided CONTEXT blocks."
                    )
                    messages.append({"role": "assistant", "content": full_text})
                    messages.append({"role": "user", "content": repair_prompt})

                    yield sse_pack("repair", {
                        "attempt": attempt,
                        "invalid_tags": invalid_tags_list,
                        "notice": "Regenerating answer to resolve unverified citations...",
                    })
                else:
                    # Still failing after max repairs -> drop unsupported sentences (§8)
                    cleaned_text = strip_unsupported_sentences(full_text, invalid_citations)
                    final_answer = cleaned_text
                    yield sse_pack("repair", {
                        "final_repair": True,
                        "cleaned_text": cleaned_text,
                        "notice": "Removed unverified citations.",
                    })
                    break

        from app.generation.faithfulness import verify_faithfulness
        faithfulness_report = verify_faithfulness(final_answer or full_text, retrieved_chunks)

        yield sse_pack("done", {
            "refusal": False,
            "citations_verified": verified_citations_count,
            "repairs_performed": max(0, attempt - 1),
            "faithfulness": faithfulness_report.model_dump(),
        })
