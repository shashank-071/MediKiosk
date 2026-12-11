"""Configuration loader for MediKiosk Streamlit prototype (supports .env and st.secrets)."""

from dataclasses import dataclass
import os
from pathlib import Path

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parents[1]
load_dotenv(BASE_DIR / ".env")


def _get_setting(key: str, default: str = "") -> str:
    """Read configuration from environment variables first, then Streamlit secrets."""
    env_val = os.getenv(key)
    if env_val is not None and str(env_val).strip() != "":
        return str(env_val).strip()
    try:
        import streamlit as st

        if key in st.secrets:
            secret_val = st.secrets[key]
            if secret_val is not None:
                return str(secret_val).strip()
    except Exception:
        pass
    return default


@dataclass(frozen=True)
class AppConfig:
    gemini_api_key: str
    gemini_model: str
    db_path: Path
    upload_dir: Path
    sample_dir: Path
    max_upload_bytes: int
    tesseract_cmd: str


def get_config() -> AppConfig:
    db_raw = _get_setting("SQLITE_DB_PATH", "data/medikiosk.db")
    db_path = Path(db_raw) if Path(db_raw).is_absolute() else BASE_DIR / db_raw
    db_path.parent.mkdir(parents=True, exist_ok=True)

    up_raw = _get_setting("UPLOAD_DIR", "uploads")
    upload_dir = Path(up_raw) if Path(up_raw).is_absolute() else BASE_DIR / up_raw
    upload_dir.mkdir(parents=True, exist_ok=True)

    sample_dir = BASE_DIR / "sample_documents"
    sample_dir.mkdir(parents=True, exist_ok=True)

    max_mb = int(_get_setting("MAX_UPLOAD_MB", "10"))
    return AppConfig(
        gemini_api_key=_get_setting("GEMINI_API_KEY", ""),
        gemini_model=_get_setting("GEMINI_MODEL", "gemini-3.5-flash-lite"),
        db_path=db_path,
        upload_dir=upload_dir,
        sample_dir=sample_dir,
        max_upload_bytes=max_mb * 1024 * 1024,
        tesseract_cmd=_get_setting("TESSERACT_CMD", ""),
    )
