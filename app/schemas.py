"""Pydantic schemas for the API surface."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, EmailStr, Field


# --- Auth ----------------------------------------------------------------
class SignupIn(BaseModel):
    full_name: str = Field(min_length=1, max_length=255)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class GoogleLoginIn(BaseModel):
    credential: str  # Google ID token (JWT) from Google Identity Services


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    full_name: str
    email: EmailStr


class MessageOut(BaseModel):
    message: str


# --- User ----------------------------------------------------------------
class UserOut(BaseModel):
    id: int
    email: EmailStr
    full_name: str
    role: str
    is_email_verified: bool
    submission_status: str

    class Config:
        from_attributes = True


# --- Documents -----------------------------------------------------------
class DocumentOut(BaseModel):
    id: int
    doc_type: str
    original_filename: str
    content_type: str
    size_bytes: int
    ai_status: str
    ai_feedback: str
    ai_confidence: int
    uploaded_at: datetime

    class Config:
        from_attributes = True


class DocTypeStatus(BaseModel):
    key: str
    label: str
    category: str
    required: bool
    allow_multiple: bool
    attested: bool
    hint: str
    uploaded: bool
    files: list[DocumentOut]


class CategoryStatus(BaseModel):
    name: str
    total_required: int
    completed_required: int
    complete: bool


class ProgressOut(BaseModel):
    submission_status: str
    required_total: int
    required_completed: int
    percent: int
    can_apply: bool
    categories: list[CategoryStatus]
    documents: list[DocTypeStatus]


# --- Verification --------------------------------------------------------
class NoteIn(BaseModel):
    body: str = Field(min_length=1)
    decision: str | None = None  # changes_requested | verified | rejected


class NoteOut(BaseModel):
    id: int
    author_name: str
    body: str
    decision: str | None
    created_at: datetime

    class Config:
        from_attributes = True


class VerificationOut(BaseModel):
    id: int
    candidate_id: int
    candidate_name: str
    candidate_email: EmailStr
    status: str
    created_at: datetime
    notes: list[NoteOut]
    has_pdf: bool
