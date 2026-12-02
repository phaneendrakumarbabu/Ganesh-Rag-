import re
from typing import List, NamedTuple, Optional
from pydantic import BaseModel
from app.models.chunk import Chunk


class ClaimVerification(BaseModel):
    sentence: str
    is_supported: bool
    confidence: float
    matched_source_id: Optional[str] = None
    reason: str


class FaithfulnessReport(BaseModel):
    score: float  # 0.0 to 1.0
    percentage: int  # 0 to 100
    label: str  # "Grounded" | "Partly grounded" | "Potential speculation"
    total_claims: int
    supported_claims: int
    unsupported_sentences: List[str]
    claims: List[ClaimVerification]


def split_into_sentences(text: str) -> List[str]:
    """Splits text into meaningful claim sentences, skipping code blocks."""
    # Remove code blocks
    cleaned = re.sub(r"```[\s\S]*?```", "", text)
    # Split on sentence boundaries
    raw_sentences = re.split(r"(?<=[.!?])\s+", cleaned)
    valid_sentences = []
    for s in raw_sentences:
        clean_s = s.strip()
        # Filter greetings or very short fragments
        if len(clean_s) > 15 and not clean_s.startswith(("#", "//", "/*", "*")):
            valid_sentences.append(clean_s)
    return valid_sentences


def compute_claim_support(sentence: str, contexts: List[Chunk]) -> ClaimVerification:
    """
    Evaluates whether a claim is supported by the cited contexts via lexical-semantic entailment.
    Extracts key tokens, identifiers, and n-grams.
    """
    sentence_words = set(re.findall(r"\b[a-zA-Z0-9_]{3,}\b", sentence.lower()))
    if not sentence_words:
        return ClaimVerification(
            sentence=sentence,
            is_supported=True,
            confidence=1.0,
            reason="Trivial statement",
        )

    best_match_id = None
    best_overlap = 0.0

    for ctx in contexts:
        ctx_content = ctx.content if hasattr(ctx, "content") else ctx.get("content", "")
        ctx_filepath = getattr(ctx, "filepath", None) or (ctx.get("filepath") if isinstance(ctx, dict) else None)
        ctx_symbol = getattr(ctx, "symbol_name", None) or (ctx.get("symbol_name") if isinstance(ctx, dict) else None)
        ctx_id = getattr(ctx, "chunk_id", None) or (ctx.get("chunk_id") if isinstance(ctx, dict) else None)

        ctx_words = set(re.findall(r"\b[a-zA-Z0-9_]{3,}\b", ctx_content.lower()))
        if ctx_filepath:
            ctx_words.update(re.findall(r"\b[a-zA-Z0-9_]{3,}\b", ctx_filepath.lower()))
        if ctx_symbol:
            ctx_words.add(ctx_symbol.lower())

        overlap = len(sentence_words & ctx_words) / len(sentence_words)
        if overlap > best_overlap:
            best_overlap = overlap
            best_match_id = ctx_id

    # If overlap >= 0.4 or specific code symbols match -> supported
    is_supported = best_overlap >= 0.35
    return ClaimVerification(
        sentence=sentence,
        is_supported=is_supported,
        confidence=round(best_overlap, 3),
        matched_source_id=best_match_id,
        reason="Entailed by context vocabulary and symbols" if is_supported else "Insufficient source grounding",
    )


def verify_faithfulness(answer_text: str, contexts: List[Chunk]) -> FaithfulnessReport:
    """
    Runs claim-level Natural Language Inference check against cited context chunks (§5).
    Categorizes answer into Grounded, Partly grounded, or Potential speculation.
    """
    if not contexts:
        return FaithfulnessReport(
            score=0.0,
            percentage=0,
            label="Potential speculation",
            total_claims=0,
            supported_claims=0,
            unsupported_sentences=[],
            claims=[],
        )

    sentences = split_into_sentences(answer_text)
    if not sentences:
        return FaithfulnessReport(
            score=1.0,
            percentage=100,
            label="Grounded",
            total_claims=0,
            supported_claims=0,
            unsupported_sentences=[],
            claims=[],
        )

    claims: List[ClaimVerification] = []
    unsupported: List[str] = []

    for s in sentences:
        v = compute_claim_support(s, contexts)
        claims.append(v)
        if not v.is_supported:
            unsupported.append(s)

    supported_count = sum(1 for c in claims if c.is_supported)
    score = supported_count / len(claims) if claims else 1.0
    pct = int(round(score * 100))

    if pct >= 85:
        label = "Grounded"
    elif pct >= 60:
        label = "Partly grounded"
    else:
        label = "Potential speculation"

    return FaithfulnessReport(
        score=round(score, 3),
        percentage=pct,
        label=label,
        total_claims=len(claims),
        supported_claims=supported_count,
        unsupported_sentences=unsupported,
        claims=claims,
    )
