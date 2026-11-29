"""Start from the repository root with python -m uvicorn project.main:app."""
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from project.api.config import get_settings
from project.api.routes import router as v1_router
from project.contracts.models import SamplePlan
from project.discovery.skills import router as discovery_router

PROJECT = Path(__file__).resolve().parent
settings = get_settings()

app = FastAPI(title="MakeWise", version="0.1.0")
app.include_router(discovery_router)
app.include_router(v1_router)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.web_origin],
    allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)
sample = SamplePlan.model_validate_json((PROJECT / "contracts/example.json").read_bytes())


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "auth_mode": "firebase" if settings.firebase_enabled else "local_dev",
        "storage_mode": "postgres" if settings.postgres_enabled else "memory",
        "model_provider": settings.model_provider,
    }


@app.get("/api/v1/example", response_model=SamplePlan)
def example() -> SamplePlan:
    return sample
