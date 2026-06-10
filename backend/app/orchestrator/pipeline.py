from __future__ import annotations

import asyncio
import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.cv_parser import CVParserAgent
from app.agents.education import EducationQualificationAgent
from app.agents.experience import ExperienceEvaluationAgent
from app.agents.hr_decision import HRDecisionAgent
from app.agents.jd_analyst import JDAnalystAgent
from app.agents.project import ProjectEvaluationAgent
from app.agents.semantic import SemanticIntelligenceAgent
from app.agents.skill_matching import SkillMatchingAgent
from app.core.llm import get_llm
from app.db.models import AuditLog, Candidate, Job
from app.services.bias_detection import detect_bias_flags
from app.services.cache import RedisCache
from app.services.embeddings import EmbeddingService
from app.services.ranking import rank_candidates


class AgentOrchestrator:
    def __init__(self) -> None:
        llm = get_llm()
        embeddings = EmbeddingService()
        self.jd_agent = JDAnalystAgent(llm)
        self.cv_agent = CVParserAgent(llm)
        self.skill_agent = SkillMatchingAgent(llm, embeddings)
        self.experience_agent = ExperienceEvaluationAgent(llm)
        self.education_agent = EducationQualificationAgent(llm)
        self.project_agent = ProjectEvaluationAgent(llm)
        self.semantic_agent = SemanticIntelligenceAgent(llm, embeddings)
        self.hr_agent = HRDecisionAgent(llm)
        self.cache = RedisCache()

    async def _audit(
        self, session: AsyncSession, job_id: uuid.UUID, agent: str, action: str, payload: dict | None, candidate_id: uuid.UUID | None = None
    ) -> None:
        from app.core.model_registry import get_model_registry

        enriched = dict(payload or {})
        enriched["model_id"] = get_model_registry().get_model_for_agent(agent)
        session.add(
            AuditLog(
                job_id=job_id,
                candidate_id=candidate_id,
                agent_name=agent,
                action=action,
                payload=enriched,
            )
        )

    async def analyze_job(self, session: AsyncSession, job: Job) -> dict[str, Any]:
        jd = await self.jd_agent.run(job_description=job.description)
        job.jd_structure = jd
        job.status = "jd_analyzed"
        await self._audit(session, job.id, "jd_analyst", "analyze_complete", jd)
        return jd

    async def parse_cv(self, session: AsyncSession, candidate: Candidate) -> dict[str, Any]:
        text = candidate.cv_raw_text or ""
        cv_hash = RedisCache.hash_text(text)
        cached = await self.cache.get_cv_parse(cv_hash)
        if cached:
            profile = cached
        else:
            profile = await self.cv_agent.run(cv_text=text)
            await self.cache.set_cv_parse(cv_hash, profile)
        candidate.profile = profile
        candidate.name = profile.get("name", candidate.name)
        candidate.email = profile.get("email")
        candidate.status = "parsed"
        if candidate.job_id:
            await self._audit(session, candidate.job_id, "cv_parser", "parse_complete", profile, candidate.id)
        return profile

    async def evaluate_candidate(
        self,
        session: AsyncSession,
        candidate: Candidate,
        jd_structure: dict[str, Any],
    ) -> dict[str, Any]:
        profile = candidate.profile or {}
        cv_text = candidate.cv_raw_text or ""

        skill_task = self.skill_agent.run(jd_structure=jd_structure, profile=profile)
        exp_task = self.experience_agent.run(jd_structure=jd_structure, profile=profile)
        edu_task = self.education_agent.run(jd_structure=jd_structure, profile=profile)
        proj_task = self.project_agent.run(jd_structure=jd_structure, profile=profile)
        sem_task = self.semantic_agent.run(jd_structure=jd_structure, profile=profile, cv_text=cv_text)

        skill_out, exp_out, edu_out, proj_out, sem_out = await asyncio.gather(
            skill_task, exp_task, edu_task, proj_task, sem_task
        )

        agent_outputs = {
            "skill_matching": skill_out,
            "experience_evaluation": exp_out,
            "education_qualification": edu_out,
            "project_evaluation": proj_out,
            "semantic_intelligence": sem_out,
        }

        hr_out = await self.hr_agent.run(
            agent_outputs=agent_outputs,
            candidate_name=profile.get("name", "Candidate"),
        )

        bias_flags = detect_bias_flags(profile, agent_outputs)
        if bias_flags:
            hr_out.setdefault("risk_flags", []).extend(bias_flags)

        agent_outputs["hr_decision"] = hr_out
        candidate.agent_outputs = agent_outputs
        candidate.final_evaluation = hr_out
        candidate.final_score = float(hr_out.get("final_score", 0))
        candidate.recommendation = hr_out.get("recommendation", "Maybe")
        candidate.status = "evaluated"

        if candidate.job_id:
            await self._audit(
                session,
                candidate.job_id,
                "hr_decision",
                "evaluation_complete",
                {"final_score": candidate.final_score, "recommendation": candidate.recommendation},
                candidate.id,
            )
        return hr_out

    async def run_full_pipeline(self, session: AsyncSession, job_id: uuid.UUID) -> list[dict[str, Any]]:
        job = await session.get(Job, job_id)
        if not job:
            raise ValueError(f"Job {job_id} not found")

        if not job.jd_structure:
            await self.analyze_job(session, job)

        jd_structure = job.jd_structure or {}
        result = await session.execute(select(Candidate).where(Candidate.job_id == job_id))
        candidates = list(result.scalars().all())

        parse_tasks = [self.parse_cv(session, c) for c in candidates if c.cv_raw_text]
        if parse_tasks:
            await asyncio.gather(*parse_tasks)

        eval_tasks = [
            self.evaluate_candidate(session, c, jd_structure)
            for c in candidates
            if c.profile or c.cv_raw_text
        ]
        if eval_tasks:
            await asyncio.gather(*eval_tasks)

        ranked_data = [
            {
                "id": str(c.id),
                "name": c.name,
                "final_score": c.final_score or 0,
                "recommendation": c.recommendation or "Maybe",
            }
            for c in candidates
        ]
        ranked = rank_candidates(ranked_data)
        for r in ranked:
            for c in candidates:
                if str(c.id) == r["id"]:
                    c.rank_position = r["rank"]
                    break

        job.status = "evaluated"
        return ranked
