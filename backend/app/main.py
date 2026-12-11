"""MediKiosk FastAPI application entrypoint with security headers and CORS."""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import get_settings


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    # Ensure upload directory exists on startup
    _ = settings.upload_path
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="MediKiosk API (SIH26047)",
        description=(
            "AI-Assisted Patient Intake, OCR Document Digitization, and Physician-Verified "
            "Medical Record Summarization API."
        ),
        version=settings.APP_VERSION,
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

    @app.middleware("http")
    async def add_security_headers(request: Request, call_next) -> Response:
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "SAMEORIGIN"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        return response

    @app.get("/health", tags=["Health"])
    def root_health() -> dict:
        return {"status": "ok", "service": settings.APP_NAME, "version": settings.APP_VERSION}

    app.include_router(api_router, prefix="/api/v1")
    return app


app = create_app()
