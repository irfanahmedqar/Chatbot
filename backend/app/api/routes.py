from __future__ import annotations

import uuid
from collections import Counter
from pathlib import Path
from typing import Any

import aiofiles
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.model_registry import get_model_registry
from app.services.embeddings import EmbeddingService
from app.db.models import Candidate, Job
from app.db.session import get_db
from app.orchestrator.pipeline import AgentOrchestrator
from app.schemas.api import (
    CreateJobRequest,
    CreateJobResponse,
    DashboardResponse,
    EvaluateRequest,
    EvaluateResponse,
    RankedCandidate,
    UploadCVsResponse,
)
from app.services.cv_extractor import extract_text_from_file
from app.services.ranking import rank_candidates, score_tier

router = APIRouter()
orchestrator = AgentOrchestrator()


@router.get("/agent-models")
async def list_agent_models() -> dict[str, Any]:
    """Per-agent LLM and embedding model assignments."""
    settings = get_settings()
    emb = EmbeddingService()
    return {
        "llm_provider": settings.llm_provider,
        "llm_base_url": settings.llm_base_url,
        "mock_mode": settings.effective_mock_llm,
        "embedding_provider": settings.embedding_provider,
        "embedding_model_active": emb.embedding_model_name,
        "assignments": get_model_registry().list_assignments(),
    }


@router.post("/create-job", response_model=CreateJobResponse)
async def create_job(body: CreateJobRequest, db: AsyncSession = Depends(get_db)) -> CreateJobResponse:
    job = Job(title=body.title, description=body.description, status="pending")
    db.add(job)
    await db.flush()
    jd = await orchestrator.analyze_job(db, job)
    return CreateJobResponse(job_id=str(job.id), status=job.status, jd_structure=jd)


@router.post("/upload-cvs", response_model=UploadCVsResponse)
async def upload_cvs(
    files: list[UploadFile] = File(...),
    job_id: str | None = Form(None),
    db: AsyncSession = Depends(get_db),
) -> UploadCVsResponse:
    settings = get_settings()
    upload_dir = Path(settings.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)

    job_uuid: uuid.UUID | None = None
    if job_id:
        job_uuid = uuid.UUID(job_id)
        job = await db.get(Job, job_uuid)
        if not job:
            raise HTTPException(404, "Job not found")

    uploaded: list[dict[str, str]] = []
    for f in files:
        content = await f.read()
        safe_name = f.filename or "cv.txt"
        dest = upload_dir / f"{uuid.uuid4()}_{safe_name}"
        async with aiofiles.open(dest, "wb") as out:
            await out.write(content)

        text = extract_text_from_file(dest)
        candidate = Candidate(
            job_id=job_uuid,
            cv_filename=safe_name,
            cv_raw_text=text,
            name=Path(safe_name).stem.replace("_", " ").title(),
            status="uploaded",
        )
        db.add(candidate)
        await db.flush()
        uploaded.append({"candidate_id": str(candidate.id), "filename": safe_name})

    return UploadCVsResponse(job_id=job_id, uploaded=uploaded, count=len(uploaded))


@router.post("/evaluate", response_model=EvaluateResponse)
async def evaluate(body: EvaluateRequest, db: AsyncSession = Depends(get_db)) -> EvaluateResponse:
    try:
        job_uuid = uuid.UUID(body.job_id)
    except ValueError as e:
        raise HTTPException(400, "Invalid job_id") from e

    ranked = await orchestrator.run_full_pipeline(db, job_uuid)
    return EvaluateResponse(
        job_id=body.job_id,
        ranked_candidates=[RankedCandidate(**r) for r in ranked],
    )


@router.get("/candidate/{candidate_id}")
async def get_candidate(candidate_id: str, db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    try:
        cid = uuid.UUID(candidate_id)
    except ValueError as e:
        raise HTTPException(400, "Invalid candidate_id") from e

    candidate = await db.get(Candidate, cid)
    if not candidate:
        raise HTTPException(404, "Candidate not found")

    outputs = candidate.agent_outputs or {}
    hr = outputs.get("hr_decision") or candidate.final_evaluation or {}
    breakdown = hr.get("score_breakdown", {})

    return {
        "id": str(candidate.id),
        "name": candidate.name,
        "email": candidate.email,
        "job_id": str(candidate.job_id) if candidate.job_id else None,
        "profile": candidate.profile,
        "final_score": candidate.final_score,
        "recommendation": candidate.recommendation,
        "tier": score_tier(candidate.final_score or 0),
        "rank": candidate.rank_position,
        "agents": {
            "skill_matching": outputs.get("skill_matching"),
            "experience_evaluation": outputs.get("experience_evaluation"),
            "education_qualification": outputs.get("education_qualification"),
            "project_evaluation": outputs.get("project_evaluation"),
            "semantic_intelligence": outputs.get("semantic_intelligence"),
            "hr_decision": hr,
        },
        "radar_chart": {
            "labels": ["Skills", "Experience", "Education", "Projects", "Semantic"],
            "values": [
                breakdown.get("skills", outputs.get("skill_matching", {}).get("score", 0)),
                breakdown.get("experience", outputs.get("experience_evaluation", {}).get("score", 0)),
                breakdown.get("education", outputs.get("education_qualification", {}).get("score", 0)),
                breakdown.get("projects", outputs.get("project_evaluation", {}).get("score", 0)),
                breakdown.get("semantic", outputs.get("semantic_intelligence", {}).get("score", 0)),
            ],
            "max_values": [40, 25, 10, 15, 10],
        },
        "strengths": hr.get("strengths", []),
        "weaknesses": hr.get("weaknesses", []),
        "risk_flags": hr.get("risk_flags", []),
        "summary": hr.get("summary", ""),
        "explainable_report": {
            "score_breakdown": breakdown,
            "inconsistencies": hr.get("inconsistencies", []),
        },
        "models_used": get_model_registry().list_assignments(),
        "embedding_model": EmbeddingService().embedding_model_name,
    }


@router.get("/dashboard", response_model=DashboardResponse)
async def dashboard(db: AsyncSession = Depends(get_db)) -> DashboardResponse:
    jobs_count = await db.scalar(select(func.count()).select_from(Job))
    candidates_count = await db.scalar(select(func.count()).select_from(Candidate))
    avg_score = await db.scalar(select(func.avg(Candidate.final_score)).where(Candidate.final_score.isnot(None)))
    avg_score = float(avg_score or 0)

    result = await db.execute(
        select(Candidate.recommendation, func.count())
        .where(Candidate.recommendation.isnot(None))
        .group_by(Candidate.recommendation)
    )
    hiring_distribution = {row[0]: row[1] for row in result.all()}

    gap_counter: Counter[str] = Counter()
    cand_result = await db.execute(select(Candidate).where(Candidate.agent_outputs.isnot(None)))
    for c in cand_result.scalars():
        missing = (c.agent_outputs or {}).get("skill_matching", {}).get("missing_skills", [])
        gap_counter.update(missing)

    skill_gaps = [{"skill": k, "count": v} for k, v in gap_counter.most_common(10)]

    top_result = await db.execute(
        select(Candidate)
        .where(Candidate.final_score.isnot(None))
        .order_by(Candidate.final_score.desc())
        .limit(5)
    )
    top = [
        {
            "id": str(c.id),
            "name": c.name,
            "final_score": c.final_score or 0,
            "recommendation": c.recommendation or "Maybe",
        }
        for c in top_result.scalars()
    ]
    top_ranked = [RankedCandidate(**r) for r in rank_candidates(top)]

    return DashboardResponse(
        total_jobs=jobs_count or 0,
        total_candidates=candidates_count or 0,
        average_score=round(avg_score, 1),
        hiring_distribution=hiring_distribution,
        skill_gap_analysis=skill_gaps,
        top_candidates=top_ranked,
    )


@router.get("/jobs/{job_id}")
async def get_job(job_id: str, db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    job = await db.get(Job, uuid.UUID(job_id))
    if not job:
        raise HTTPException(404, "Job not found")
    result = await db.execute(select(Candidate).where(Candidate.job_id == job.id))
    candidates = result.scalars().all()
    return {
        "id": str(job.id),
        "title": job.title,
        "description": job.description,
        "status": job.status,
        "jd_structure": job.jd_structure,
        "candidates": [
            {
                "id": str(c.id),
                "name": c.name,
                "final_score": c.final_score,
                "recommendation": c.recommendation,
                "status": c.status,
            }
            for c in candidates
        ],
    }
