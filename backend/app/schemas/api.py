from __future__ import annotations

import uuid
from typing import Any

from pydantic import BaseModel, Field


class CreateJobRequest(BaseModel):
    title: str = "Untitled Role"
    description: str = Field(..., min_length=50)


class CreateJobResponse(BaseModel):
    job_id: str
    status: str
    jd_structure: dict[str, Any] | None = None


class UploadCVsResponse(BaseModel):
    job_id: str | None
    uploaded: list[dict[str, str]]
    count: int


class EvaluateRequest(BaseModel):
    job_id: str


class RankedCandidate(BaseModel):
    id: str
    name: str
    final_score: float
    recommendation: str
    rank: int | None = None
    tier: str | None = None
    is_top_3: bool | None = None


class EvaluateResponse(BaseModel):
    job_id: str
    ranked_candidates: list[RankedCandidate]


class DashboardResponse(BaseModel):
    total_jobs: int
    total_candidates: int
    average_score: float
    hiring_distribution: dict[str, int]
    skill_gap_analysis: list[dict[str, Any]]
    top_candidates: list[RankedCandidate]
