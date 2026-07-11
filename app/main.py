"""Application entrypoint. Run with: uvicorn app.main:app --reload"""
from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .config import settings
from .database import SessionLocal, init_db
from .document_config import CATEGORIES, DOCUMENT_TYPES
from .models import Role, User
from .routers import auth, documents, verification
from .security import hash_password

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"


def seed_hr_account() -> None:
    db = SessionLocal()
    try:
        existing = db.query(User).filter(User.email == settings.SEED_HR_EMAIL.lower()).first()
        if not existing:
            db.add(User(
                email=settings.SEED_HR_EMAIL.lower(),
                full_name=settings.SEED_HR_NAME,
                hashed_password=hash_password(settings.SEED_HR_PASSWORD),
                role=Role.hr, is_email_verified=True, auth_provider="password",
            ))
            db.commit()
            print(f"[seed] created HR account: {settings.SEED_HR_EMAIL}")
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    seed_hr_account()
    yield


app = FastAPI(title=settings.APP_NAME, version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if settings.ENV != "production" else [settings.BASE_URL],
    allow_credentials=True, allow_methods=["*"], allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(documents.router)
app.include_router(verification.router)


@app.get("/api/health")
def health():
    return {
        "status": "ok", "app": settings.APP_NAME,
        "smtp": settings.smtp_configured, "ai": settings.groq_configured,
        "google": settings.google_configured,
    }


@app.get("/api/document-config")
def document_config():
    """The document taxonomy consumed by the frontend to render uploaders/stepper."""
    return {"categories": CATEGORIES, "documents": DOCUMENT_TYPES}


# --- Serve the frontend --------------------------------------------------
@app.get("/")
def index():
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/dashboard.html")
def dashboard():
    return FileResponse(FRONTEND_DIR / "dashboard.html")


@app.get("/verify.html")
def verify_page():
    return FileResponse(FRONTEND_DIR / "verify.html")


# Static assets (css/js/assets). Mounted last so API routes take precedence.
app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")
