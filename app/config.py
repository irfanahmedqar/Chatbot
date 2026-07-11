"""Central configuration. All values are read from environment variables so the
app runs out-of-the-box with SQLite and no secrets, and can be hardened for
production purely through the environment."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


class Settings:
    # --- Core -------------------------------------------------------------
    APP_NAME: str = os.getenv("APP_NAME", "Qarshi HR Document System")
    ENV: str = os.getenv("ENV", "development")
    SECRET_KEY: str = os.getenv("SECRET_KEY", "change-me-in-production-please")
    BASE_URL: str = os.getenv("BASE_URL", "http://localhost:8000").rstrip("/")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "1440"))

    # --- Database ---------------------------------------------------------
    DATABASE_URL: str = os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR/'qarshi_hr.db'}")

    # --- Storage ----------------------------------------------------------
    UPLOAD_DIR: Path = Path(os.getenv("UPLOAD_DIR", str(BASE_DIR / "uploads")))
    MAX_UPLOAD_MB: int = int(os.getenv("MAX_UPLOAD_MB", "15"))
    ALLOWED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".webp"}

    # --- Email (SMTP) -----------------------------------------------------
    SMTP_HOST: str = os.getenv("SMTP_HOST", "")
    SMTP_PORT: int = int(os.getenv("SMTP_PORT", "587"))
    SMTP_USER: str = os.getenv("SMTP_USER", "")
    SMTP_PASSWORD: str = os.getenv("SMTP_PASSWORD", "")
    SMTP_FROM: str = os.getenv("SMTP_FROM", "Qarshi HR <no-reply@qarshi.com>")
    SMTP_USE_TLS: bool = _bool("SMTP_USE_TLS", True)
    HR_EMAIL: str = os.getenv("HR_EMAIL", "hr.verification@qarshi.com")

    # --- Google Sign-In ---------------------------------------------------
    GOOGLE_CLIENT_ID: str = os.getenv("GOOGLE_CLIENT_ID", "")

    # --- Groq AI ----------------------------------------------------------
    GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
    GROQ_TEXT_MODEL: str = os.getenv("GROQ_TEXT_MODEL", "llama-3.3-70b-versatile")
    GROQ_VISION_MODEL: str = os.getenv("GROQ_VISION_MODEL", "meta-llama/llama-4-scout-17b-16e-instruct")
    AI_ENABLED: bool = _bool("AI_ENABLED", True)

    # --- Seed HR account (created on first startup if it doesn't exist) ----
    # --- Auth behaviour ---------------------------------------------------
    # When False (default), users can sign up with email + password and use the
    # app immediately. Set REQUIRE_EMAIL_VERIFICATION=true to require confirming
    # the email address before login.
    REQUIRE_EMAIL_VERIFICATION: bool = _bool("REQUIRE_EMAIL_VERIFICATION", False)

    # --- Seed HR account (created on first startup if it doesn't exist) ----
    SEED_HR_EMAIL: str = os.getenv("SEED_HR_EMAIL", "hr@qarshi.com")
    SEED_HR_PASSWORD: str = os.getenv("SEED_HR_PASSWORD", "ChangeMe#123")
    SEED_HR_NAME: str = os.getenv("SEED_HR_NAME", "HR Verification Officer")

    @property
    def smtp_configured(self) -> bool:
        return bool(self.SMTP_HOST and self.SMTP_USER)

    @property
    def groq_configured(self) -> bool:
        return bool(self.GROQ_API_KEY) and self.AI_ENABLED

    @property
    def google_configured(self) -> bool:
        return bool(self.GOOGLE_CLIENT_ID)


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    s.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    return s


settings = get_settings()
