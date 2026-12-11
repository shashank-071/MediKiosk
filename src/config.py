"""Configuration loader for MediKiosk Streamlit prototype."""

from dataclasses import dataclass
import os
from pathlib import Path

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parents[1]
load_dotenv(BASE_DIR / ".env")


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
    db_raw = os.getenv("SQLITE_DB_PATH", "data/medikiosk.db")
    db_path = Path(db_raw) if Path(db_raw).is_absolute() else BASE_DIR / db_raw
    db_path.parent.mkdir(parents=True, exist_ok=True)

    up_raw = os.getenv("UPLOAD_DIR", "uploads")
    upload_dir = Path(up_raw) if Path(up_raw).is_absolute() else BASE_DIR / up_raw
    upload_dir.mkdir(parents=True, exist_ok=True)

    sample_dir = BASE_DIR / "sample_documents"
    sample_dir.mkdir(parents=True, exist_ok=True)

    max_mb = int(os.getenv("MAX_UPLOAD_MB", "10"))
    return AppConfig(
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip(),
        db_path=db_path,
        upload_dir=upload_dir,
        sample_dir=sample_dir,
        max_upload_bytes=max_mb * 1024 * 1024,
        tesseract_cmd=os.getenv("TESSERACT_CMD", "").strip(),
    )
