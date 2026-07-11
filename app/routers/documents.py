"""Document upload, listing, progress computation, and file streaming."""
from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import (APIRouter, Depends, File, HTTPException, UploadFile,
                     status)
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from ..ai_utils import validate_document
from ..config import settings
from ..database import get_db
from ..deps import audit, get_current_user, require_verified_candidate
from ..document_config import (CATEGORIES, DOC_BY_KEY, DOCUMENT_TYPES,
                               REQUIRED_KEYS, documents_in_category,
                               is_valid_key)
from ..models import Document, Role, SubmissionStatus, User
from ..schemas import (CategoryStatus, DocTypeStatus, DocumentOut, ProgressOut)

router = APIRouter(prefix="/api/documents", tags=["documents"])


def _user_documents(db: Session, user_id: int):
    return db.query(Document).filter(Document.owner_id == user_id).order_by(Document.uploaded_at).all()


def build_progress(db: Session, user: User) -> ProgressOut:
    docs = _user_documents(db, user.id)
    by_type: dict[str, list[Document]] = {}
    for d in docs:
        by_type.setdefault(d.doc_type, []).append(d)

    doc_statuses: list[DocTypeStatus] = []
    for meta in DOCUMENT_TYPES:
        files = by_type.get(meta["key"], [])
        doc_statuses.append(DocTypeStatus(
            key=meta["key"], label=meta["label"], category=meta["category"],
            required=meta["required"], allow_multiple=meta["allow_multiple"],
            attested=meta["attested"], hint=meta["hint"],
            uploaded=bool(files),
            files=[DocumentOut.model_validate(f) for f in files],
        ))

    completed_required = sum(1 for k in REQUIRED_KEYS if by_type.get(k))
    required_total = len(REQUIRED_KEYS)
    percent = round(completed_required / required_total * 100) if required_total else 0

    categories: list[CategoryStatus] = []
    for cat in CATEGORIES:
        req_in_cat = [d for d in documents_in_category(cat) if d["required"]]
        done = sum(1 for d in req_in_cat if by_type.get(d["key"]))
        categories.append(CategoryStatus(
            name=cat, total_required=len(req_in_cat), completed_required=done,
            complete=(len(req_in_cat) > 0 and done == len(req_in_cat)),
        ))

    can_apply = (completed_required == required_total
                 and user.submission_status in (SubmissionStatus.collecting,
                                                 SubmissionStatus.changes_requested))
    return ProgressOut(
        submission_status=user.submission_status.value,
        required_total=required_total, required_completed=completed_required,
        percent=percent, can_apply=can_apply,
        categories=categories, documents=doc_statuses,
    )


@router.get("/progress", response_model=ProgressOut)
def progress(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return build_progress(db, user)


@router.post("/upload/{doc_type}", response_model=DocumentOut, status_code=201)
async def upload(doc_type: str, file: UploadFile = File(...),
                 user: User = Depends(require_verified_candidate),
                 db: Session = Depends(get_db)):
    if not is_valid_key(doc_type):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown document type.")
    if user.submission_status not in (SubmissionStatus.collecting,
                                      SubmissionStatus.changes_requested):
        raise HTTPException(status.HTTP_409_CONFLICT,
                            "Your file is under review and can't be changed right now.")

    ext = Path(file.filename or "").suffix.lower()
    if ext not in settings.ALLOWED_EXTENSIONS:
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            f"Unsupported file type. Allowed: {', '.join(sorted(settings.ALLOWED_EXTENSIONS))}")

    data = await file.read()
    if len(data) > settings.MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                            f"File exceeds {settings.MAX_UPLOAD_MB} MB limit.")

    meta = DOC_BY_KEY[doc_type]
    user_dir = settings.UPLOAD_DIR / f"user_{user.id}"
    user_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f"{doc_type}_{uuid.uuid4().hex[:8]}{ext}"
    stored_path = user_dir / stored_name
    stored_path.write_bytes(data)

    # Single-file doc types replace any previous upload.
    if not meta["allow_multiple"]:
        for old in db.query(Document).filter(Document.owner_id == user.id,
                                             Document.doc_type == doc_type).all():
            Path(old.stored_path).unlink(missing_ok=True)
            db.delete(old)
        db.commit()

    doc = Document(
        owner_id=user.id, doc_type=doc_type,
        original_filename=file.filename or stored_name,
        stored_path=str(stored_path), content_type=file.content_type or "",
        size_bytes=len(data),
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)

    # AI validation (advisory, non-blocking).
    result = validate_document(doc_type, stored_path)
    doc.ai_status = result["status"]
    doc.ai_confidence = result["confidence"]
    doc.ai_feedback = result["feedback"]
    db.commit()
    db.refresh(doc)

    audit(db, user, "document_upload", f"{doc_type}:{doc.original_filename}")
    return doc


@router.delete("/{doc_id}", response_model=DocumentOut)
def delete_document(doc_id: int, user: User = Depends(require_verified_candidate),
                    db: Session = Depends(get_db)):
    doc = db.get(Document, doc_id)
    if not doc or doc.owner_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found.")
    if user.submission_status not in (SubmissionStatus.collecting,
                                      SubmissionStatus.changes_requested):
        raise HTTPException(status.HTTP_409_CONFLICT, "File is under review.")
    Path(doc.stored_path).unlink(missing_ok=True)
    db.delete(doc)
    db.commit()
    audit(db, user, "document_delete", f"{doc.doc_type}:{doc.original_filename}")
    return doc


@router.get("/file/{doc_id}")
def download_document(doc_id: int, download: bool = False,
                      user: User = Depends(get_current_user),
                      db: Session = Depends(get_db)):
    doc = db.get(Document, doc_id)
    if not doc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found.")
    # Owners and HR/admins may view.
    if doc.owner_id != user.id and user.role not in (Role.hr, Role.admin):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Not allowed.")
    path = Path(doc.stored_path)
    if not path.exists():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "File missing on server.")
    # Inline by default so it renders in the browser/viewer; ?download=1 to save.
    disposition = "attachment" if download else "inline"
    return FileResponse(path, filename=doc.original_filename,
                        content_disposition_type=disposition)
