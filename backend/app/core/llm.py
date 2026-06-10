"""OpenAI-compatible LLM client with per-agent model routing (Ollama / vLLM / OpenAI)."""

from __future__ import annotations

import json
import re
from typing import Any

from openai import AsyncOpenAI
from tenacity import retry, stop_after_attempt, wait_exponential

from app.core.config import get_settings
from app.core.model_registry import get_model_registry


def _extract_json(text: str) -> dict[str, Any]:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{[\s\S]*\}", text)
        if match:
            return json.loads(match.group())
        raise


class LLMClient:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.registry = get_model_registry()
        self._client: AsyncOpenAI | None = None
        if not self.settings.effective_mock_llm:
            self._client = self._build_client()

    def _build_client(self) -> AsyncOpenAI:
        if self.settings.llm_provider == "openai":
            return AsyncOpenAI(api_key=self.settings.openai_api_key)
        # Ollama, vLLM, LocalAI — OpenAI-compatible /v1
        return AsyncOpenAI(
            api_key=self.settings.llm_api_key or "ollama",
            base_url=self.settings.llm_base_url,
        )

    def model_for_agent(self, agent_name: str) -> str:
        return self.registry.get_model_for_agent(agent_name)

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=8))
    async def complete_json(
        self,
        agent_name: str,
        system_prompt: str,
        user_prompt: str,
        mock_response: dict[str, Any] | None = None,
        *,
        model: str | None = None,
        max_tokens: int | None = None,
    ) -> dict[str, Any]:
        if self.settings.effective_mock_llm:
            if mock_response is not None:
                return mock_response
            return {"error": "mock_response required in mock mode"}

        assert self._client is not None
        model_id = model or self.model_for_agent(agent_name)
        tokens = max_tokens or self.settings.llm_max_tokens
        # HR agent needs room for summary + lists
        if agent_name == "hr_decision":
            tokens = max(tokens, 3072)

        kwargs: dict[str, Any] = {
            "model": model_id,
            "temperature": self.settings.llm_temperature,
            "max_tokens": tokens,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        # JSON mode — supported on Ollama (recent) & OpenAI; graceful fallback
        try:
            response = await self._client.chat.completions.create(
                **kwargs,
                response_format={"type": "json_object"},
            )
        except Exception:
            kwargs["messages"][0]["content"] += " Respond with valid JSON only."
            response = await self._client.chat.completions.create(**kwargs)

        content = response.choices[0].message.content or "{}"
        return _extract_json(content)

    async def embed_openai(self, texts: list[str]) -> list[list[float]]:
        assert self._client is not None
        resp = await self._client.embeddings.create(
            model=self.settings.openai_embedding_model,
            input=texts,
        )
        return [d.embedding for d in resp.data]


_llm: LLMClient | None = None


def get_llm() -> LLMClient:
    global _llm
    if _llm is None:
        _llm = LLMClient()
    return _llm
