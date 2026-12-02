import re
from typing import NamedTuple, Tuple


class IntentClassification(NamedTuple):
    label: str  # "lexical_heavy" | "dense_heavy" | "balanced"
    dense_weight: float
    bm25_weight: float
    reason: str


# Regex rules for code identifiers, error codes, camelCase, PascalCase, snake_case, backticks
CODE_IDENTIFIER_REGEX = re.compile(r"(`[^`]+`|\b[a-zA-Z0-9]+_[a-zA-Z0-9_]+\b|\b[a-z]+[A-Z][a-zA-Z0-9]*\b|\b[A-Z][a-z0-9]+[A-Z][a-zA-Z0-9]*\b)")
ERROR_CODE_REGEX = re.compile(r"\b(ERR_[A-Z0-9_]+|HTTP[_\s]?[1-5]\d{2}|[1-5]\d{2}\s+(OK|NOT_FOUND|BAD_REQUEST|UNAUTHORIZED|INTERNAL_SERVER_ERROR))\b", re.IGNORECASE)
FILE_PATH_REGEX = re.compile(r"\b[\w\-\.\/]+\.(py|ts|tsx|js|jsx|go|rs|java|c|cpp|h|json|yaml|yml|md|pdf)\b", re.IGNORECASE)
CONCEPTUAL_REGEX = re.compile(r"\b(how|why|overview|explain|architecture|design|comparison|contrast|trade-off|summary|discuss)\b", re.IGNORECASE)


def classify_query_intent(query: str) -> IntentClassification:
    """
    Rule-first intent classifier for RRF weight adaptation.
    Assigns asymmetric weights to lexical (BM25) vs dense (vector) branches.
    """
    clean_q = query.strip()
    if not clean_q:
        return IntentClassification("balanced", 0.5, 0.5, "empty query")

    # 1. Error codes -> lexical heavy
    if ERROR_CODE_REGEX.search(clean_q):
        return IntentClassification("lexical_heavy", 0.25, 0.75, "error code detected")

    # 2. File path or code symbols -> lexical heavy
    has_code_id = bool(CODE_IDENTIFIER_REGEX.search(clean_q))
    has_file = bool(FILE_PATH_REGEX.search(clean_q))
    if has_code_id or has_file:
        return IntentClassification("lexical_heavy", 0.3, 0.7, "exact code identifier or filename")

    # 3. Conceptual / abstract question -> dense heavy
    if CONCEPTUAL_REGEX.search(clean_q):
        return IntentClassification("dense_heavy", 0.75, 0.25, "conceptual / architectural query")

    # 4. Long natural language query (> 10 words) without code symbols -> dense heavy
    words = clean_q.split()
    if len(words) >= 10:
        return IntentClassification("dense_heavy", 0.65, 0.35, "long natural language query")

    # 5. Short keyword query without punctuation -> balanced
    return IntentClassification("balanced", 0.5, 0.5, "general hybrid query")
