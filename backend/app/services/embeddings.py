from __future__ import annotations

from typing import Any

import numpy as np

from app.core.embeddings_provider import get_embeddings_provider


class EmbeddingService:
    """BGE-small / E5 embeddings for skill similarity and semantic scoring."""

    def __init__(self) -> None:
        self.provider = get_embeddings_provider()

    @staticmethod
    def _cosine(a: list[float], b: list[float]) -> float:
        va, vb = np.array(a), np.array(b)
        denom = np.linalg.norm(va) * np.linalg.norm(vb)
        if denom == 0:
            return 0.0
        return float(np.dot(va, vb) / denom)

    async def cosine_similarity(self, text_a: str, text_b: str) -> float:
        vecs = await self.provider.encode([text_a, text_b])
        return self._cosine(vecs[0], vecs[1])

    async def skill_similarity(
        self, jd_skills: list[str], cv_skills: list[str]
    ) -> list[dict[str, Any]]:
        if not jd_skills or not cv_skills:
            return []
        all_skills = jd_skills + cv_skills
        vecs = await self.provider.encode(all_skills)
        jd_vecs = vecs[: len(jd_skills)]
        cv_vecs = vecs[len(jd_skills) :]
        pairs: list[dict[str, Any]] = []
        for i, jd in enumerate(jd_skills):
            best_score, best_cv = 0.0, None
            for j, cv in enumerate(cv_skills):
                sim = self._cosine(jd_vecs[i], cv_vecs[j])
                if sim > best_score:
                    best_score, best_cv = sim, cv
            if best_cv and best_score > 0.5:
                pairs.append({"jd_skill": jd, "cv_skill": best_cv, "similarity": round(best_score, 3)})
        return pairs

    @property
    def embedding_model_name(self) -> str:
        return self.provider.active_model_name
