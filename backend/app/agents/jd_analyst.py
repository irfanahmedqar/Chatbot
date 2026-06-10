from __future__ import annotations

from typing import Any

from app.agents.base import BaseAgent


class JDAnalystAgent(BaseAgent):
    name = "jd_analyst"

    async def run(self, job_description: str, **kwargs: Any) -> dict[str, Any]:
        user = f"""Analyze this job description and return structured hiring criteria.

Job Description:
{job_description}

Return JSON with exactly these keys:
must_have_skills (array of strings),
nice_to_have_skills (array of strings),
experience_range (string, e.g. "3-5 years"),
education_requirements (string),
key_responsibilities (array of strings),
domain_keywords (array of strings),
evaluation_weights (object with skills:40, experience:25, education:10, projects:15, semantic:10)"""

        mock = {
            "must_have_skills": ["Python", "FastAPI", "PostgreSQL", "async programming"],
            "nice_to_have_skills": ["React", "Docker", "Redis", "LLM APIs"],
            "experience_range": "3-5 years",
            "education_requirements": "Bachelor's in CS or related field",
            "key_responsibilities": [
                "Build scalable backend APIs",
                "Design multi-agent AI systems",
                "Collaborate with frontend team",
            ],
            "domain_keywords": ["backend", "AI", "SaaS", "recruitment"],
            "evaluation_weights": {
                "skills": 40,
                "experience": 25,
                "education": 10,
                "projects": 15,
                "semantic": 10,
            },
        }
        return await self.complete_json(user, mock_response=mock)
