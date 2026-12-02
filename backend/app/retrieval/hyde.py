import asyncio
import logging
from typing import Dict, List, Optional
from app.generation.llm import LLMProvider

logger = logging.getLogger("rag_assistant.hyde")


class QueryExpander:
    """
    Query expansion + HyDE (Hypothetical Document Embeddings).
    Generates 1-2 rewrites or a hypothetical snippet to improve recall for abstract queries.
    Results are cached in memory for sub-millisecond repeated queries.
    """

    def __init__(self, llm_provider: Optional[LLMProvider] = None):
        self.llm = llm_provider
        self._cache: Dict[str, List[str]] = {}

    async def expand_query(
        self,
        query: str,
        generate_hypothetical: bool = False,
    ) -> List[str]:
        """
        Returns list of queries including original query, rewrites, and optional hypothetical document.
        """
        clean_q = query.strip()
        if not clean_q:
            return [query]

        cache_key = f"{clean_q}|hyde={generate_hypothetical}"
        if cache_key in self._cache:
            return self._cache[cache_key]

        if not self.llm:
            return [clean_q]

        prompt = (
            f"You are a technical query expansion engine. Given this user question:\n"
            f"\"{clean_q}\"\n\n"
            f"Provide 2 concise search rewrites focusing on technical identifiers, keywords, and synonyms. "
            f"Output one rewrite per line. No introduction, no numbered list."
        )

        if generate_hypothetical:
            prompt = (
                f"Write a short, hypothetical technical documentation paragraph (3 sentences) that directly "
                f"answers the question:\n\"{clean_q}\"\n"
                f"Use technical terms, function names, and architecture concepts."
            )

        try:
            messages = [
                {"role": "system", "content": "You are a concise search query expansion assistant."},
                {"role": "user", "content": prompt},
            ]
            response = await asyncio.wait_for(
                self.llm.generate(messages, temperature=0.3),
                timeout=4.0,
            )

            expansions = [clean_q]
            if generate_hypothetical:
                if response.strip():
                    expansions.append(response.strip()[:400])
            else:
                lines = [line.strip().lstrip("-*0123456789. ") for line in response.splitlines() if line.strip()]
                for l in lines[:2]:
                    if l and l.lower() != clean_q.lower() and l not in expansions:
                        expansions.append(l)

            self._cache[cache_key] = expansions
            return expansions

        except Exception as e:
            logger.debug("HyDE / Query expansion skipped or timed out: %s", e)
            return [clean_q]


query_expander = QueryExpander()
