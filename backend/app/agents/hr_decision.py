from __future__ import annotations

from typing import Any

from app.agents.base import BaseAgent


class HRDecisionAgent(BaseAgent):
    name = "hr_decision"

    async def run(
        self,
        agent_outputs: dict[str, Any],
        candidate_name: str = "Candidate",
        **kwargs: Any,
    ) -> dict[str, Any]:
        user = f"""You are a senior HR recruiter. Synthesize all agent evaluations for {candidate_name}.

Agent Outputs:
{agent_outputs}

Tasks:
1. Sum normalized scores (skills max 40, experience 25, education 10, projects 15, semantic 10)
2. Detect scoring inconsistencies
3. Assign recommendation: "Strong Hire" (90+), "Hire" (75-89), "Maybe" (60-74), "Reject" (<60)
4. final_score is 0-100

Return JSON:
final_score (number),
recommendation (string),
summary (string),
strengths (array),
weaknesses (array),
risk_flags (array),
score_breakdown (object with each dimension score),
inconsistencies (array)"""

        skills = agent_outputs.get("skill_matching", {})
        exp = agent_outputs.get("experience_evaluation", {})
        edu = agent_outputs.get("education_qualification", {})
        proj = agent_outputs.get("project_evaluation", {})
        sem = agent_outputs.get("semantic_intelligence", {})

        raw = (
            float(skills.get("score", 0))
            + float(exp.get("score", 0))
            + float(edu.get("score", 0))
            + float(proj.get("score", 0))
            + float(sem.get("score", 0))
        )

        mock = {
            "final_score": round(raw, 1),
            "recommendation": _recommendation(raw),
            "summary": f"{candidate_name} presents a solid profile with aggregate score {raw:.0f}/100.",
            "strengths": ["Strong technical skill overlap", "Relevant project experience"],
            "weaknesses": skills.get("missing_skills", [])[:3] or ["Minor skill gaps"],
            "risk_flags": [],
            "score_breakdown": {
                "skills": skills.get("score", 0),
                "experience": exp.get("score", 0),
                "education": edu.get("score", 0),
                "projects": proj.get("score", 0),
                "semantic": sem.get("score", 0),
            },
            "inconsistencies": [],
        }
        result = await self.complete_json(user, mock_response=mock)
        result["final_score"] = min(100, max(0, float(result.get("final_score", raw))))
        if "recommendation" not in result:
            result["recommendation"] = _recommendation(result["final_score"])
        return result


def _recommendation(score: float) -> str:
    if score >= 90:
        return "Strong Hire"
    if score >= 75:
        return "Hire"
    if score >= 60:
        return "Maybe"
    return "Reject"
