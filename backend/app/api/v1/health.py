"""Health check endpoints for monitoring and deployment verification."""

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.services.ocr_service import resolve_tesseract_cmd


router = APIRouter(tags=["Health"])


@router.get("/health")
def health_check(db: Session = Depends(get_db)) -> dict:
    """Verify API, database, OCR, and AI provider readiness."""
    settings = get_settings()
    db_status = "ok"
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:  # pragma: no cover - surfaced during outages
        db_status = f"error: {type(exc).__name__}"

    tesseract_path = resolve_tesseract_cmd()
    ai_configured = bool(settings.GEMINI_API_KEY or settings.GROQ_API_KEY or settings.AI_PROVIDER == "ollama")

    return {
        "status": "healthy" if db_status == "ok" else "degraded",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.APP_ENV,
        "database": db_status,
        "ocr_tesseract_available": bool(tesseract_path),
        "ai_provider": settings.AI_PROVIDER,
        "ai_configured": ai_configured,
    }
