from __future__ import annotations

from typing import Any

from app.agents.base import BaseAgent


class EducationQualificationAgent(BaseAgent):
    name = "education_qualification"

    async def run(
        self,
        jd_structure: dict[str, Any],
        profile: dict[str, Any],
        **kwargs: Any,
    ) -> dict[str, Any]:
        user = f"""Evaluate education fit (max score 10).

JD Education Requirements: {jd_structure.get('education_requirements', '')}
Candidate Education: {profile.get('education', [])}

Return JSON: score (0-10), education_fit (string)"""

        from app.core.config import get_settings
        from app.services.heuristic_scoring import education_score

        mock = education_score(jd_structure, profile) if get_settings().effective_mock_llm else {
            "score": 8,
            "education_fit": "B.S. CS meets bachelor's requirement.",
        }
        result = await self.complete_json(user, mock_response=mock)
        result["score"] = min(10, max(0, float(result.get("score", 0))))
        return result
