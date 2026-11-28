"""Start from the repository root with python -m uvicorn project.main:app."""
import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from project.contracts.models import SamplePlan

PROJECT = Path(__file__).resolve().parent
load_dotenv(PROJECT.parent / ".env")
app = FastAPI(title="MakeWise", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[os.getenv("WEB_ORIGIN", "http://localhost:5173")],
    allow_methods=["GET"],
)
sample = SamplePlan.model_validate_json((PROJECT / "contracts/example.json").read_bytes())


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/v1/example", response_model=SamplePlan)
def example() -> SamplePlan:
    return sample
