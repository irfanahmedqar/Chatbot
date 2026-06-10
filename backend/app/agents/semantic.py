from __future__ import annotations

from typing import Any

from app.agents.base import BaseAgent
from app.services.embeddings import EmbeddingService


class SemanticIntelligenceAgent(BaseAgent):
    name = "semantic_intelligence"

    def __init__(self, llm: Any, embedding_service: EmbeddingService) -> None:
        super().__init__(llm)
        self.embeddings = embedding_service

    async def run(
        self,
        jd_structure: dict[str, Any],
        profile: dict[str, Any],
        cv_text: str = "",
        **kwargs: Any,
    ) -> dict[str, Any]:
        jd_blob = " ".join(
            jd_structure.get("must_have_skills", [])
            + jd_structure.get("key_responsibilities", [])
            + jd_structure.get("domain_keywords", [])
        )
        profile_blob = " ".join(
            profile.get("skills", [])
            + [p.get("description", "") for p in profile.get("projects", [])]
            + [e.get("description", "") for e in profile.get("experience", [])]
        )
        similarity = await self.embeddings.cosine_similarity(jd_blob, profile_blob or cv_text[:3000])

        user = f"""Semantic career fit analysis (max score 10).

JD Summary: {jd_blob[:2000]}
Profile Summary: {profile_blob[:2000]}
Embedding cosine similarity: {similarity:.4f}

Evaluate hidden skill match, contextual relevance, career trajectory.

Return JSON: score (0-10), semantic_similarity (0.0-1.0 float), reasoning (string)"""

        from app.core.config import get_settings
        from app.services.heuristic_scoring import semantic_score

        mock = semantic_score(jd_structure, profile, similarity) if get_settings().effective_mock_llm else {
            "score": 8,
            "semantic_similarity": round(similarity, 4),
            "reasoning": "Strong trajectory in backend AI systems matching role domain.",
        }
        result = await self.complete_json(user, mock_response=mock)
        result["score"] = min(10, max(0, float(result.get("score", 0))))
        result["semantic_similarity"] = min(1.0, max(0.0, float(result.get("semantic_similarity", similarity))))
        result["embedding_model"] = self.embeddings.embedding_model_name
        result["llm_model"] = self.model_id
        return result
