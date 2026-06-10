from __future__ import annotations

from typing import Any

from app.agents.base import BaseAgent


class CVParserAgent(BaseAgent):
    name = "cv_parser"

    async def run(self, cv_text: str, **kwargs: Any) -> dict[str, Any]:
        user = f"""Parse this CV/resume into structured JSON.

CV Text:
{cv_text[:12000]}

Return JSON with keys:
name (string),
email (string or null),
skills (array of strings),
experience (array of objects with role, company, years, description),
total_experience_years (number),
education (array of objects with degree, institution, year),
projects (array of objects with name, description, technologies, impact),
tools_technologies (array of strings)"""

        first_line = cv_text.strip().split("\n")[0][:80] if cv_text else "Unknown Candidate"
        mock = {
            "name": first_line if len(first_line) < 60 else "Unknown Candidate",
            "email": "alex.chen@email.com",
            "skills": ["Python", "FastAPI", "PostgreSQL", "Docker", "OpenAI API"],
            "experience": [
                {
                    "role": "Senior Backend Engineer",
                    "company": "TechCorp",
                    "years": 3,
                    "description": "Built async APIs and ML pipelines",
                },
                {
                    "role": "Software Engineer",
                    "company": "StartupXYZ",
                    "years": 2,
                    "description": "Full-stack development",
                },
            ],
            "total_experience_years": 5,
            "education": [
                {
                    "degree": "B.S. Computer Science",
                    "institution": "State University",
                    "year": 2018,
                }
            ],
            "projects": [
                {
                    "name": "AI Hiring Assistant",
                    "description": "Multi-agent recruitment system",
                    "technologies": ["Python", "FastAPI", "OpenAI"],
                    "impact": "Reduced screening time by 60%",
                }
            ],
            "tools_technologies": ["Python", "FastAPI", "PostgreSQL", "Redis", "Docker"],
        }
        return await self.complete_json(user, mock_response=mock)
