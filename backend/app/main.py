"""FastAPI entrypoint for Paytm Business Twin AI (independent hackathon prototype)."""

from __future__ import annotations

import json
import os
from contextlib import asynccontextmanager
from pathlib import Path

os.environ.setdefault("LOKY_MAX_CPU_COUNT", "4")

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import (
    assistant,
    auth,
    forecast,
    inventory_import,
    merchants,
    privacy,
    reports,
    simulation,
)
from app.config import get_settings
from app.db import check_db_ready
from app.ml.forecast import load_trusted_model_bundle

settings = get_settings()

if settings.app_env.lower() == "production" and not settings.cookie_secure:
    raise RuntimeError("Production mode requires COOKIE_SECURE=true and non-demo configuration.")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    load_trusted_model_bundle(settings.model_artifact_path)
    yield


app = FastAPI(
    title="Paytm Business Twin AI API",
    version="0.1.0",
    lifespan=lifespan,
    description=(
        "Independent hackathon prototype (Team Melonwave) • Synthetic demo data only. "
        "Not an official Paytm service, credit score, or licensed lender."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_origin_regex=settings.cors_origin_regex or None,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-CSRF-Token"],
)

app.include_router(auth.router)
app.include_router(privacy.router)
app.include_router(merchants.router)
app.include_router(forecast.router)
app.include_router(simulation.router)
app.include_router(inventory_import.router)
app.include_router(reports.router)
app.include_router(assistant.router)


@app.get("/api/health")
def health_check() -> dict[str, object]:
    """Report live DB and trained ML model readiness without leaking secrets."""
    db_ok, db_status = check_db_ready()
    model_path = Path(settings.model_artifact_path)
    metrics_path = Path(settings.model_metrics_path)
    model_ready = model_path.is_file() and metrics_path.is_file()
    model_version = None
    if metrics_path.is_file():
        try:
            payload = json.loads(metrics_path.read_text(encoding="utf-8"))
            model_version = payload.get("model_version")
        except Exception:
            model_ready = False
    return {
        "status": "ok" if db_ok else "degraded",
        "prototype_notice": "Independent hackathon prototype • Demo data only",
        "db_ready": db_ok,
        "db_status": db_status,
        "model_ready": model_ready,
        "model_version": model_version,
        "demo_mode": settings.allow_demo_mode,
        "external_ai_calls": False,
    }
