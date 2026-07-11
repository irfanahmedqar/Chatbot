"""Verification workflow: candidate applies, PDF is compiled and emailed to HR,
HR reviews and records notes/decisions, and responses are emailed to candidates."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..deps import audit, get_current_user, require_hr, require_verified_candidate
from ..document_config import REQUIRED_KEYS
from ..email_utils import (send_candidate_response_email, send_hr_submission_email)
from ..models import (Document, Note, Role, SubmissionStatus, User,
                      VerificationRequest)
from ..pdf_utils import compile_documents
from ..schemas import MessageOut, NoteIn, NoteOut, VerificationOut

router = APIRouter(prefix="/api/verification", tags=["verification"])

STATUS_LABELS = {
    SubmissionStatus.collecting: "Collecting documents",
    SubmissionStatus.submitted: "Submitted for verification",
    SubmissionStatus.under_review: "Under review",
    SubmissionStatus.changes_requested: "Changes requested",
    SubmissionStatus.verified: "Verified",
    SubmissionStatus.rejected: "Rejected",
}


def _to_out(req: VerificationRequest, candidate: User) -> VerificationOut:
    return VerificationOut(
        id=req.id, candidate_id=candidate.id, candidate_name=candidate.full_name,
        candidate_email=candidate.email, status=req.status.value,
        created_at=req.created_at,
        notes=[NoteOut.model_validate(n) for n in req.notes],
        has_pdf=bool(req.compiled_pdf_path and Path(req.compiled_pdf_path).exists()),
    )


# --- Candidate -----------------------------------------------------------
@router.post("/apply", response_model=MessageOut)
def apply_for_verification(user: User = Depends(require_verified_candidate),
                           db: Session = Depends(get_db)):
    if user.submission_status not in (SubmissionStatus.collecting,
                                      SubmissionStatus.changes_requested):
        raise HTTPException(status.HTTP_409_CONFLICT,
                            "You have already applied for verification.")

    docs = db.query(Document).filter(Document.owner_id == user.id).all()
    have = {d.doc_type for d in docs}
    missing = [k for k in REQUIRED_KEYS if k not in have]
    if missing:
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            "Please upload all required documents before applying.")

    pdf_path = compile_documents(user.full_name, user.email, docs)

    req = VerificationRequest(
        candidate_id=user.id, status=SubmissionStatus.submitted,
        compiled_pdf_path=str(pdf_path),
    )
    db.add(req)
    user.submission_status = SubmissionStatus.submitted
    db.commit()
    db.refresh(req)

    review_link = f"{settings.BASE_URL}/verify.html"
    send_hr_submission_email(settings.HR_EMAIL, user.full_name, user.email,
                             review_link, pdf_path)
    audit(db, user, "apply_verification", f"request:{req.id}")
    return MessageOut(message="Your file was submitted to HR for verification.")


@router.get("/mine", response_model=list[VerificationOut])
def my_requests(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    reqs = (db.query(VerificationRequest)
            .filter(VerificationRequest.candidate_id == user.id)
            .order_by(VerificationRequest.created_at.desc()).all())
    return [_to_out(r, user) for r in reqs]


# --- HR ------------------------------------------------------------------
@router.get("/queue", response_model=list[VerificationOut])
def queue(_: User = Depends(require_hr), db: Session = Depends(get_db)):
    reqs = (db.query(VerificationRequest)
            .order_by(VerificationRequest.created_at.desc()).all())
    out = []
    for r in reqs:
        candidate = db.get(User, r.candidate_id)
        if candidate:
            out.append(_to_out(r, candidate))
    return out


@router.get("/{request_id}", response_model=VerificationOut)
def get_request(request_id: int, user: User = Depends(get_current_user),
                db: Session = Depends(get_db)):
    req = db.get(VerificationRequest, request_id)
    if not req:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Request not found.")
    if user.role not in (Role.hr, Role.admin) and req.candidate_id != user.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Not allowed.")
    # Opening a submitted request marks it under review.
    if user.role in (Role.hr, Role.admin) and req.status == SubmissionStatus.submitted:
        req.status = SubmissionStatus.under_review
        candidate = db.get(User, req.candidate_id)
        if candidate:
            candidate.submission_status = SubmissionStatus.under_review
        db.commit()
    candidate = db.get(User, req.candidate_id)
    return _to_out(req, candidate)


@router.get("/{request_id}/pdf")
def download_pdf(request_id: int, download: bool = False,
                 user: User = Depends(require_hr),
                 db: Session = Depends(get_db)):
    req = db.get(VerificationRequest, request_id)
    if not req or not req.compiled_pdf_path:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "PDF not found.")
    path = Path(req.compiled_pdf_path)
    if not path.exists():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "PDF missing on server.")
    disposition = "attachment" if download else "inline"
    return FileResponse(path, media_type="application/pdf", filename=path.name,
                        content_disposition_type=disposition)


@router.get("/{request_id}/documents")
def request_documents(request_id: int, _: User = Depends(require_hr),
                      db: Session = Depends(get_db)):
    req = db.get(VerificationRequest, request_id)
    if not req:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Request not found.")
    docs = db.query(Document).filter(Document.owner_id == req.candidate_id).all()
    return [{
        "id": d.id, "doc_type": d.doc_type, "filename": d.original_filename,
        "content_type": d.content_type, "size_bytes": d.size_bytes,
        "ai_status": d.ai_status, "ai_feedback": d.ai_feedback,
        "ai_confidence": d.ai_confidence,
        "url": f"/api/documents/file/{d.id}",
    } for d in docs]


@router.post("/{request_id}/note", response_model=VerificationOut)
def add_note(request_id: int, payload: NoteIn, hr: User = Depends(require_hr),
             db: Session = Depends(get_db)):
    req = db.get(VerificationRequest, request_id)
    if not req:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Request not found.")

    decision = None
    if payload.decision:
        try:
            decision = SubmissionStatus(payload.decision)
        except ValueError:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid decision.")
        if decision not in (SubmissionStatus.changes_requested,
                            SubmissionStatus.verified, SubmissionStatus.rejected):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Unsupported decision.")

    note = Note(request_id=req.id, author_id=hr.id, author_name=hr.full_name,
                body=payload.body.strip(), decision=decision)
    db.add(note)

    if decision is not None:
        req.status = decision
        candidate = db.get(User, req.candidate_id)
        if candidate:
            candidate.submission_status = decision
        if decision in (SubmissionStatus.verified, SubmissionStatus.rejected):
            req.resolved_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(req)
    audit(db, hr, "hr_note", f"request:{req.id} decision:{decision.value if decision else 'none'}")

    candidate = db.get(User, req.candidate_id)
    return _to_out(req, candidate)


@router.post("/{request_id}/respond", response_model=MessageOut)
def respond_to_candidate(request_id: int, hr: User = Depends(require_hr),
                         db: Session = Depends(get_db)):
    req = db.get(VerificationRequest, request_id)
    if not req:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Request not found.")
    candidate = db.get(User, req.candidate_id)
    if not candidate:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Candidate not found.")
    if not req.notes:
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            "Add at least one note before responding.")

    latest = req.notes[-1]
    dashboard = f"{settings.BASE_URL}/dashboard.html"
    send_candidate_response_email(
        candidate.email, candidate.full_name,
        STATUS_LABELS.get(req.status, req.status.value), latest.body, dashboard)
    audit(db, hr, "respond_candidate", f"request:{req.id} -> {candidate.email}")
    return MessageOut(message=f"Response emailed to {candidate.email}.")
