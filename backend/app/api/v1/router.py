"""Top-level API v1 router."""

from fastapi import APIRouter

from app.api.v1 import admin, auth, documents, health, medical_records, patients, summaries


api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(patients.router)
api_router.include_router(medical_records.router)
api_router.include_router(documents.router)
api_router.include_router(summaries.router)
api_router.include_router(admin.router)
