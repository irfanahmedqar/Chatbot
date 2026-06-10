from __future__ import annotations

from typing import Any

from app.agents.base import BaseAgent


class ExperienceEvaluationAgent(BaseAgent):
    name = "experience_evaluation"

    async def run(
        self,
        jd_structure: dict[str, Any],
        profile: dict[str, Any],
        **kwargs: Any,
    ) -> dict[str, Any]:
        user = f"""Evaluate experience relevance (max score 25).

JD Experience Range: {jd_structure.get('experience_range', '')}
JD Domain Keywords: {jd_structure.get('domain_keywords', [])}
JD Responsibilities: {jd_structure.get('key_responsibilities', [])}
Candidate Experience: {profile.get('experience', [])}
Total Years: {profile.get('total_experience_years', 0)}

Return JSON: score (0-25), experience_summary (string), alignment ("Low"|"Medium"|"High")"""

        from app.core.config import get_settings
        from app.services.heuristic_scoring import experience_score

        mock = experience_score(jd_structure, profile) if get_settings().effective_mock_llm else {
            "score": 20,
            "experience_summary": "5 years with strong backend and API focus aligned to role.",
            "alignment": "High",
        }
        result = await self.complete_json(user, mock_response=mock)
        result["score"] = min(25, max(0, float(result.get("score", 0))))
        return result
