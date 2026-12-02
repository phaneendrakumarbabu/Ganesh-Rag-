import asyncio
import json
from abc import ABC, abstractmethod
from typing import Any, AsyncIterator, Dict, List, Optional
import httpx
from app.config import settings


class LLMProvider(ABC):
    @abstractmethod
    def stream(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.2,
        **kwargs,
    ) -> AsyncIterator[str]:
        """Stream generated text tokens asynchronously."""
        pass

    async def generate(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.2,
        **kwargs,
    ) -> str:
        """Non-streaming text generation by accumulating stream tokens."""
        tokens = []
        async for token in self.stream(messages, temperature=temperature, **kwargs):
            tokens.append(token)
        return "".join(tokens)


class FakeLLM(LLMProvider):
    """
    Scripted Fake LLM for deterministic testing (§0.5).
    Yields tokens word-by-word with optional repair simulation.
    """
    def __init__(
        self,
        scripted_responses: Optional[List[str]] = None,
        default_response: Optional[str] = None,
    ):
        self.scripted_responses = scripted_responses or []
        self.default_response = default_response
        self._call_count = 0

    async def stream(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.2,
        **kwargs,
    ) -> AsyncIterator[str]:
        if self._call_count < len(self.scripted_responses):
            response_text = self.scripted_responses[self._call_count]
        elif self.default_response:
            response_text = self.default_response
        else:
            response_text = None

        if not response_text:
            # Dynamically ground response using CONTEXT blocks in prompt if available
            import re
            user_text = ""
            for m in messages:
                if m.get("role") == "user":
                    user_text = m.get("content", "")
                    break

            blocks = re.findall(r"SOURCE:\s*(\[Source:\s*[^\]]+\])(.*?)(?=SOURCE:|$)", user_text, re.DOTALL)
            if blocks:
                q_match = re.search(r"QUESTION:\s*(.*)", user_text, re.DOTALL)
                question = q_match.group(1).lower() if q_match else ""
                q_words = set(re.findall(r"\w+", question))

                best_source = blocks[0][0]
                best_score = -1
                for src, content in blocks:
                    c_words = set(re.findall(r"\w+", content.lower()))
                    overlap = len(q_words & c_words)
                    if overlap > best_score:
                        best_score = overlap
                        best_source = src
                response_text = f"Based on the indexed sources, the requested information is specified in {best_source}."
            else:
                response_text = "Standard verified response based on provided context."

        self._call_count += 1

        # Stream words as tokens with tiny yield
        words = response_text.split(" ")
        for i, word in enumerate(words):
            chunk = word if i == 0 else f" {word}"
            yield chunk
            await asyncio.sleep(0.005)


class OpenAICompatibleLLM(LLMProvider):
    """
    Standard OpenAI-compatible streaming client (covers OpenAI, Ollama, vLLM, Groq).
    """
    def __init__(
        self,
        base_url: str = settings.LLM_BASE_URL,
        api_key: str = settings.LLM_API_KEY,
        model: str = settings.LLM_MODEL,
        num_ctx: Optional[int] = None,
    ):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.num_ctx = num_ctx

    async def stream(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.2,
        **kwargs,
    ) -> AsyncIterator[str]:
        headers = {
            "Content-Type": "application/json",
        }
        if self.api_key and self.api_key.strip():
            headers["Authorization"] = f"Bearer {self.api_key.strip()}"
        num_ctx = kwargs.get("num_ctx") or self.num_ctx
        options: Dict[str, Any] = {}
        if num_ctx:
            options["num_ctx"] = num_ctx
        if "options" in kwargs and isinstance(kwargs["options"], dict):
            options.update(kwargs["options"])

        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": min(temperature, 0.2),
            "stream": True,
        }
        if options:
            payload["options"] = options
            payload["extra_body"] = {"options": options}

        async with httpx.AsyncClient(timeout=120.0) as client:
            async with client.stream(
                "POST",
                f"{self.base_url}/chat/completions",
                headers=headers,
                json=payload,
            ) as response:
                if response.status_code != 200:
                    err_body = await response.aread()
                    raise RuntimeError(f"LLM API Error ({response.status_code}): {err_body.decode('utf-8')}")

                async for line in response.aiter_lines():
                    if not line:
                        continue
                    if line.startswith("data: "):
                        data_str = line[6:].strip()
                        if data_str == "[DONE]":
                            break
                        try:
                            parsed = json.loads(data_str)
                            delta = parsed["choices"][0].get("delta", {})
                            content = delta.get("content")
                            if content:
                                yield content
                        except json.JSONDecodeError:
                            continue
