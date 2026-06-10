from __future__ import annotations

from typing import Any

from app.agents.base import BaseAgent


class ProjectEvaluationAgent(BaseAgent):
    name = "project_evaluation"

    async def run(
        self,
        jd_structure: dict[str, Any],
        profile: dict[str, Any],
        **kwargs: Any,
    ) -> dict[str, Any]:
        user = f"""Evaluate projects (max score 15).

JD Responsibilities: {jd_structure.get('key_responsibilities', [])}
JD Must-Have Skills: {jd_structure.get('must_have_skills', [])}
Candidate Projects: {profile.get('projects', [])}

Return JSON: score (0-15), project_strength ("Weak"|"Moderate"|"Strong"), highlights (array of strings)"""

        from app.core.config import get_settings
        from app.services.heuristic_scoring import project_score

        mock = project_score(jd_structure, profile) if get_settings().effective_mock_llm else {
            "score": 12,
            "project_strength": "Strong",
            "highlights": ["AI Hiring Assistant directly relevant to multi-agent systems"],
        }
        result = await self.complete_json(user, mock_response=mock)
        result["score"] = min(15, max(0, float(result.get("score", 0))))
        return result
