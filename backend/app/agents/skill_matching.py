from __future__ import annotations

from typing import Any

from app.agents.base import BaseAgent
from app.services.embeddings import EmbeddingService


class SkillMatchingAgent(BaseAgent):
    name = "skill_matching"

    def __init__(self, llm: Any, embedding_service: EmbeddingService) -> None:
        super().__init__(llm)
        self.embeddings = embedding_service

    async def run(
        self,
        jd_structure: dict[str, Any],
        profile: dict[str, Any],
        **kwargs: Any,
    ) -> dict[str, Any]:
        must_have = jd_structure.get("must_have_skills", [])
        nice_to_have = jd_structure.get("nice_to_have_skills", [])
        cv_skills = profile.get("skills", []) + profile.get("tools_technologies", [])

        semantic_pairs = await self.embeddings.skill_similarity(
            must_have + nice_to_have, cv_skills
        )

        user = f"""Score skill match for hiring (max score 40).

JD Must-Have: {must_have}
JD Nice-to-Have: {nice_to_have}
CV Skills: {cv_skills}
Embedding similarity hints: {semantic_pairs}

Rules: exact matches score highest; partial/related skills score lower; max score is 40.

Return JSON: score (0-40), matched_skills (array), missing_skills (array), related_skills (array)"""

        from app.core.config import get_settings
        from app.services.heuristic_scoring import skill_score

        mock = skill_score(jd_structure, profile) if get_settings().effective_mock_llm else {
            "score": 32,
            "matched_skills": ["Python", "FastAPI", "PostgreSQL"],
            "missing_skills": ["Kubernetes"],
            "related_skills": ["Docker", "async programming"],
        }
        result = await self.complete_json(user, mock_response=mock)
        result["score"] = min(40, max(0, float(result.get("score", 0))))
        return result
