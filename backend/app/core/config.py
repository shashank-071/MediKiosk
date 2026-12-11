"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parents[2]
ROOT_ENV_FILE = BASE_DIR.parent / ".env"
LOCAL_ENV_FILE = BASE_DIR / ".env"


class Settings(BaseSettings):
    """Strongly typed configuration for the MediKiosk backend."""

    model_config = SettingsConfigDict(
        env_file=[str(ROOT_ENV_FILE), str(LOCAL_ENV_FILE)],
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "MediKiosk"
    APP_VERSION: str = "1.0.0"
    APP_ENV: str = "development"
    APP_DEBUG: bool = False

    SECRET_KEY: str = Field(
        default="dev-insecure-change-in-production-medikiosk-sih26047-secret-key",
        min_length=32,
    )
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    DATABASE_URL: str = (
        "postgresql+psycopg://medikiosk:medikiosk_dev_password@localhost:5432/medikiosk"
    )

    UPLOAD_DIR: str = "storage/uploads"
    MAX_UPLOAD_SIZE_MB: int = 10
    ALLOWED_EXTENSIONS: str = "pdf,jpg,jpeg,png"

    TESSERACT_CMD: str = ""
    OCR_DPI: int = 300

    AI_PROVIDER: str = "gemini"
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "llama-3.3-70b-versatile"
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "llama3.2"
    AI_TIMEOUT_SECONDS: int = 45

    DEMO_ADMIN_EMAIL: str = "admin@medikiosk.local"
    DEMO_ADMIN_PASSWORD: str = "Admin@MediKiosk2026!"
    DEMO_DOCTOR_EMAIL: str = "dr.sharma@medikiosk.local"
    DEMO_DOCTOR_PASSWORD: str = "Doctor@MediKiosk2026!"
    DEMO_STAFF_EMAIL: str = "intake@medikiosk.local"
    DEMO_STAFF_PASSWORD: str = "Intake@MediKiosk2026!"

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def allowed_extensions_set(self) -> set[str]:
        return {ext.strip().lower().lstrip(".") for ext in self.ALLOWED_EXTENSIONS.split(",") if ext.strip()}

    @property
    def max_upload_size_bytes(self) -> int:
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    @property
    def upload_path(self) -> Path:
        p = Path(self.UPLOAD_DIR)
        if not p.is_absolute():
            p = BASE_DIR / p
        p.mkdir(parents=True, exist_ok=True)
        return p


@lru_cache
def get_settings() -> Settings:
    return Settings()
