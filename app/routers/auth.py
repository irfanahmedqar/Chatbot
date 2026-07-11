"""Authentication: email/password signup with mandatory email verification,
login, email-verification callback, and Google Sign-In."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..deps import audit, get_current_user
from ..email_utils import send_verification_email
from ..models import Role, User
from ..schemas import (GoogleLoginIn, LoginIn, MessageOut, SignupIn, TokenOut,
                       UserOut)
from ..security import (create_access_token, create_email_verification_token,
                        decode_token, hash_password, verify_password)

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _token_response(user: User) -> TokenOut:
    return TokenOut(
        access_token=create_access_token(user.id),
        role=user.role.value,
        full_name=user.full_name,
        email=user.email,
    )


@router.post("/signup", status_code=201)
def signup(payload: SignupIn, db: Session = Depends(get_db)):
    email = payload.email.lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists.")

    require_verify = settings.REQUIRE_EMAIL_VERIFICATION
    user = User(
        email=email,
        full_name=payload.full_name.strip(),
        hashed_password=hash_password(payload.password),
        role=Role.candidate,
        auth_provider="password",
        is_email_verified=not require_verify,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    audit(db, user, "signup", f"candidate {user.email}")

    if require_verify:
        token = create_email_verification_token(user.id)
        link = f"{settings.BASE_URL}/api/auth/verify-email?token={token}"
        send_verification_email(user.email, user.full_name, link)
        return {"message": "Account created. Check your email to confirm your address.",
                "verification_required": True}

    # Simple signup: log the user straight in.
    return {"access_token": create_access_token(user.id), "token_type": "bearer",
            "role": user.role.value, "full_name": user.full_name, "email": user.email,
            "verification_required": False}


@router.get("/verify-email", response_class=HTMLResponse)
def verify_email(token: str, db: Session = Depends(get_db)):
    user_id = decode_token(token, "email_verify")
    ok = False
    if user_id is not None:
        user = db.get(User, user_id)
        if user:
            user.is_email_verified = True
            db.commit()
            audit(db, user, "email_verified")
            ok = True
    heading = "Email confirmed" if ok else "Link invalid or expired"
    sub = ("You can close this tab and sign in to the portal."
           if ok else "Please request a new verification email from the sign-in page.")
    color = "#16A34A" if ok else "#D31820"
    return HTMLResponse(f"""<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{heading}</title>
<style>body{{font-family:system-ui,Arial,sans-serif;background:#f4f5f7;display:grid;
place-items:center;height:100vh;margin:0;color:#1a1a1a}}
.card{{background:#fff;border:1px solid #e5e7eb;border-radius:16px;padding:40px;max-width:420px;
text-align:center;box-shadow:0 10px 40px rgba(0,0,0,.06)}}
.dot{{width:56px;height:56px;border-radius:50%;background:{color};margin:0 auto 18px;display:grid;
place-items:center;color:#fff;font-size:28px}}
a{{display:inline-block;margin-top:22px;background:#D31820;color:#fff;text-decoration:none;
padding:12px 24px;border-radius:9px;font-weight:700}}</style></head>
<body><div class="card"><div class="dot">{"✓" if ok else "!"}</div>
<h2 style="margin:0 0 8px">{heading}</h2><p style="color:#6b7280;margin:0">{sub}</p>
<a href="{settings.BASE_URL}/">Go to sign in</a></div></body></html>""")


@router.post("/resend-verification", response_model=MessageOut)
def resend_verification(payload: LoginIn, db: Session = Depends(get_db)):
    # Reuses LoginIn shape (email + password) to prove ownership before resending.
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if user and verify_password(payload.password, user.hashed_password) and not user.is_email_verified:
        token = create_email_verification_token(user.id)
        link = f"{settings.BASE_URL}/api/auth/verify-email?token={token}"
        send_verification_email(user.email, user.full_name, link)
    # Always return the same message (don't leak account existence).
    return MessageOut(message="If the account exists and is unverified, a new link has been sent.")


@router.post("/login", response_model=TokenOut)
def login(payload: LoginIn, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Incorrect email or password.")
    if settings.REQUIRE_EMAIL_VERIFICATION and not user.is_email_verified:
        raise HTTPException(status.HTTP_403_FORBIDDEN,
                            "Please confirm your email before signing in.")
    audit(db, user, "login")
    return _token_response(user)


@router.post("/google", response_model=TokenOut)
def google_login(payload: GoogleLoginIn, db: Session = Depends(get_db)):
    if not settings.google_configured:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Google Sign-In is not configured.")
    try:
        from google.auth.transport import requests as g_requests
        from google.oauth2 import id_token
        info = id_token.verify_oauth2_token(
            payload.credential, g_requests.Request(), settings.GOOGLE_CLIENT_ID)
    except Exception:  # noqa: BLE001
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid Google credential.")

    email = (info.get("email") or "").lower()
    if not email or not info.get("email_verified", False):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Google account email is not verified.")

    user = db.query(User).filter(User.email == email).first()
    if not user:
        user = User(
            email=email, full_name=info.get("name", ""),
            role=Role.candidate, auth_provider="google", is_email_verified=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        audit(db, user, "signup", "via google")
    else:
        user.is_email_verified = True  # Google emails are verified
        db.commit()
    audit(db, user, "login", "via google")
    return _token_response(user)


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user


@router.get("/config")
def public_config():
    """Non-secret config the frontend needs (e.g. whether to show Google button)."""
    return {
        "google_client_id": settings.GOOGLE_CLIENT_ID if settings.google_configured else "",
        "ai_enabled": settings.groq_configured,
        "app_name": settings.APP_NAME,
        "require_email_verification": settings.REQUIRE_EMAIL_VERIFICATION,
    }
