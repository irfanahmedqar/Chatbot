"""Shared FastAPI dependencies for authentication and authorization."""
from __future__ import annotations

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .database import get_db
from .models import AuditLog, Role, User
from .security import decode_token

bearer = HTTPBearer(auto_error=False)


def get_current_user(
    request: Request,
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User:
    # Prefer the Authorization header; fall back to a ?token= query param so
    # that file/PDF links opened directly in a new browser tab still work
    # (a plain browser navigation can't send an Authorization header).
    token = creds.credentials if creds else request.query_params.get("token")
    if not token:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated")
    user_id = decode_token(token, "access")
    if user_id is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token")
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User not found")
    return user


def require_verified_candidate(user: User = Depends(get_current_user)) -> User:
    if not user.is_email_verified:
        raise HTTPException(status.HTTP_403_FORBIDDEN,
                            "Please verify your email before uploading documents.")
    return user


def require_hr(user: User = Depends(get_current_user)) -> User:
    if user.role not in (Role.hr, Role.admin):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "HR access required.")
    return user


def audit(db: Session, actor: User | None, action: str, detail: str = "") -> None:
    db.add(AuditLog(
        actor_id=actor.id if actor else None,
        actor_email=actor.email if actor else "system",
        action=action, detail=detail,
    ))
    db.commit()
