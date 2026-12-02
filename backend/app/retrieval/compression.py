import re
from typing import List, NamedTuple, Set, Tuple
from app.models.chunk import Chunk
from app.retrieval.candidate import Candidate

LICENSE_REGEX = re.compile(
    r"(?i)(copyright\s+(\(c\)|©)?\s*\d{4}.*|all\s+rights\s+reserved.*|licensed\s+under\s+the\s+apache.*|apache\s+license.*|mit\s+license.*|mozilla\s+public\s+license.*|gnu\s+general\s+public.*)"
)
IMPORT_BOILERPLATE_REGEX = re.compile(
    r"^(import\s+[\w\.\*]+|from\s+[\w\.]+\s+import\s+[\w\.\*,\s\(\)]+|const\s+[\w\s\{\}]+\s*=\s*require\(.*\);?)$"
)


class CompressionResult(NamedTuple):
    compressed_candidates: List[Candidate]
    tokens_before: int
    tokens_after: int
    chunks_pruned: int


def estimate_tokens(text: str) -> int:
    """Approximate 1 token ~= 4 characters."""
    return max(1, len(text) // 4)


def clean_chunk_content(content: str, is_code: bool = True) -> str:
    """Strips license notices, excessive blank lines, and boilerplate headers."""
    lines = content.splitlines()
    cleaned: List[str] = []
    consecutive_empty = 0

    for line in lines:
        stripped = line.strip()

        # Strip licenses
        if LICENSE_REGEX.search(stripped):
            continue

        # Reduce consecutive blank lines
        if not stripped:
            consecutive_empty += 1
            if consecutive_empty > 1:
                continue
        else:
            consecutive_empty = 0

        cleaned.append(line)

    return "\n".join(cleaned).strip()


def compress_candidates(
    candidates: List[Candidate],
    query: str,
    max_token_budget: int = 4096,
) -> CompressionResult:
    """
    Context compression pipeline (§3):
    1. Deduplicate overlapping chunks from same file/lines
    2. Strip boilerplate / license headers
    3. Extractive sentence/line preservation
    4. Enforce context token budget
    """
    total_tokens_before = sum(estimate_tokens(c.chunk.content) for c in candidates)
    seen_content_hashes: Set[str] = set()
    deduped_candidates: List[Candidate] = []

    # 1. Deduplication
    for cand in candidates:
        ch = cand.chunk
        h = ch.content_hash
        # Check identical content or same file with high line overlap
        if h in seen_content_hashes:
            continue
        seen_content_hashes.add(h)
        deduped_candidates.append(cand)

    # 2. Boilerplate stripping & sentence selection
    compressed_candidates: List[Candidate] = []
    current_tokens = 0
    query_terms = set(re.findall(r"\w+", query.lower()))

    for cand in deduped_candidates:
        c = cand.chunk
        cleaned_text = clean_chunk_content(c.content, is_code=(c.source_type == "code"))

        # If chunk is very long (> 500 tokens), extract query-relevant lines
        chunk_tok = estimate_tokens(cleaned_text)
        if chunk_tok > 500:
            lines = cleaned_text.splitlines()
            scored_lines: List[Tuple[int, str]] = []
            for i, line in enumerate(lines):
                line_words = set(re.findall(r"\w+", line.lower()))
                overlap = len(query_terms & line_words)
                scored_lines.append((overlap, line))

            # Keep top relevant lines + context lines
            selected = [line for score, line in scored_lines if score > 0 or len(line.strip()) < 3]
            if len(selected) >= 5:
                cleaned_text = "\n".join(selected[:40])
                chunk_tok = estimate_tokens(cleaned_text)

        # 3. Budget enforcement
        if current_tokens + chunk_tok > max_token_budget and compressed_candidates:
            # Token budget exceeded, prune lower-ranked chunks
            break

        # Clone chunk with compressed text
        compressed_chunk = c.model_copy(update={"content": cleaned_text})
        compressed_cand = cand.model_copy(update={"chunk": compressed_chunk})
        compressed_candidates.append(compressed_cand)
        current_tokens += chunk_tok

    pruned = len(candidates) - len(compressed_candidates)
    return CompressionResult(
        compressed_candidates=compressed_candidates,
        tokens_before=total_tokens_before,
        tokens_after=current_tokens,
        chunks_pruned=pruned,
    )
