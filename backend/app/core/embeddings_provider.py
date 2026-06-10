"""BGE-small / E5 local embeddings for Semantic & Skill Matching agents."""

from __future__ import annotations

import asyncio
import hashlib
from typing import Any

import numpy as np

from app.core.config import get_settings


class EmbeddingsProvider:
    """Loads sentence-transformers models (BGE-small primary, E5 fallback)."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self._model: Any = None
        self._model_name: str | None = None
        self._lock = asyncio.Lock()

    async def _get_model(self):
        if self._model is not None:
            return self._model
        async with self._lock:
            if self._model is not None:
                return self._model
            return await asyncio.to_thread(self._load_model_sync)

    def _load_model_sync(self):
        from sentence_transformers import SentenceTransformer

        primary = self.settings.embedding_model
        fallback = self.settings.embedding_fallback_model
        for name in (primary, fallback):
            try:
                model = SentenceTransformer(name)
                self._model = model
                self._model_name = name
                return model
            except Exception:
                continue
        raise RuntimeError(f"Could not load embedding models: {primary}, {fallback}")

    @staticmethod
    def _pseudo_vec(text: str, dim: int = 384) -> list[float]:
        h = hashlib.sha256(text.encode()).digest()
        return [((h[i % len(h)] / 255.0) * 2 - 1) for i in range(dim)]

    async def encode(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        if self.settings.effective_mock_embeddings:
            return [self._pseudo_vec(t) for t in texts]

        if self.settings.embedding_provider == "openai":
            from app.core.llm import get_llm

            return await get_llm().embed_openai(texts)

        model = await self._get_model()
        vectors = await asyncio.to_thread(
            lambda: model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
        )
        return [v.tolist() if hasattr(v, "tolist") else list(v) for v in vectors]

    @property
    def active_model_name(self) -> str:
        return self._model_name or self.settings.embedding_model


_provider: EmbeddingsProvider | None = None


def get_embeddings_provider() -> EmbeddingsProvider:
    global _provider
    if _provider is None:
        _provider = EmbeddingsProvider()
    return _provider
