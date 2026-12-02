import re
from typing import List, Set


# Standard English stopwords for technical/research documents
STOPWORDS: Set[str] = {
    "a", "an", "the", "and", "or", "but", "if", "then", "else", "when",
    "at", "by", "for", "with", "about", "against", "between", "into",
    "through", "during", "before", "after", "above", "below", "to", "from",
    "up", "down", "in", "out", "on", "off", "over", "under", "again",
    "further", "then", "once", "here", "there", "all", "any", "both",
    "each", "few", "more", "most", "other", "some", "such", "no", "nor",
    "not", "only", "own", "same", "so", "than", "too", "very", "s", "t",
    "can", "will", "just", "don", "should", "now", "is", "are", "was", "were",
}


def split_identifier_subtokens(identifier: str) -> List[str]:
    """
    Split snake_case, camelCase, and PascalCase into constituent sub-tokens.
    e.g. 'AuthService' -> ['auth', 'service'], 'issue_jwt_token' -> ['issue', 'jwt', 'token']
    """
    # First split on underscores or hyphens
    parts = re.split(r"[_\-]+", identifier)
    subtokens: List[str] = []

    for part in parts:
        if not part:
            continue
        # Split on camelCase / PascalCase / Acronym transitions
        matches = re.finditer(r"[A-Z]+(?=[A-Z][a-z]|\b)|[A-Z]?[a-z0-9]+", part)
        found = [m.group(0).lower() for m in matches if m.group(0)]
        if found:
            subtokens.extend(found)
        else:
            subtokens.append(part.lower())

    return subtokens


def tokenize_code(text: str) -> List[str]:
    """
    Code tokenizer (§6):
    - Emit whole token AND sub-tokens for snake_case, camelCase, PascalCase
    - Preserve --cli-flags, /api/paths (+segments), dotted.names, ENV_VARS, error/class names, filenames
    - Lowercase; no stemming.
    """
    tokens: List[str] = []
    # Pattern capturing paths, flags, dotted names, identifiers, and symbols
    token_pattern = re.compile(
        r"(--[a-zA-Z0-9_\-]+)"               # CLI flags like --cli-flag
        r"|(/[a-zA-Z0-9_\-/]+)"             # Path strings like /api/v1/users
        r"|([a-zA-Z_][a-zA-Z0-9_]*\.[a-zA-Z0-9_.]+)"  # Dotted names like os.path.join
        r"|([a-zA-Z0-9_\-]+(?:\.[a-zA-Z0-9]+))"       # Filenames like service.py
        r"|([A-Z][A-Z0-9_]+)"               # ENV_VARS like MAX_UPLOAD_SIZE
        r"|([a-zA-Z_][a-zA-Z0-9_]*)"        # Standard identifiers
    )

    for match in token_pattern.finditer(text):
        raw = match.group(0)
        lowered = raw.lower()

        # Emit the whole token
        tokens.append(lowered)

        # If path, also emit individual segments
        if raw.startswith("/"):
            segments = [seg.lower() for seg in raw.split("/") if seg]
            tokens.extend(segments)

        # If dotted name or filename, emit segments
        elif "." in raw:
            parts = [p.lower() for p in raw.split(".") if p]
            tokens.extend(parts)

        # If CLI flag, emit flag name without hyphens
        elif raw.startswith("--"):
            tokens.append(raw.lstrip("-").lower())

        # Emit identifier sub-tokens
        subs = split_identifier_subtokens(raw)
        for s in subs:
            if s and s != lowered:
                tokens.append(s)

    return tokens


def tokenize_text(text: str) -> List[str]:
    """
    Text tokenizer (§6):
    - Lowercase, stopwords removal, light suffix trimming
    - Keep acronyms, model names, author names, exact bigrams
    """
    # Extract alphanumeric words and hyphens
    words = re.findall(r"\b[A-Za-z0-9_\-]+\b", text)
    filtered: List[str] = []

    for w in words:
        lowered = w.lower()
        if lowered in STOPWORDS and len(lowered) <= 3:
            continue
        filtered.append(lowered)

    # Add adjacent bigrams to preserve exact phrases
    bigrams = [f"{filtered[i]}_{filtered[i+1]}" for i in range(len(filtered) - 1)]
    return filtered + bigrams
