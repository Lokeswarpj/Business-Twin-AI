"""FastAPI entrypoint for Paytm Business Twin AI (independent hackathon prototype)."""

from __future__ import annotations

import json
import os
from contextlib import asynccontextmanager
from pathlib import Path

os.environ.setdefault("LOKY_MAX_CPU_COUNT", "4")

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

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


_DIST_DIR = Path(settings.frontend_dist_dir)
_INDEX_HTML = _DIST_DIR / "index.html"
if _INDEX_HTML.is_file():
    _DIST_ROOT = _DIST_DIR.resolve()
    _ASSETS_DIR = _DIST_DIR / "assets"
    if _ASSETS_DIR.is_dir():
        app.mount("/assets", StaticFiles(directory=str(_ASSETS_DIR)), name="frontend-assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_frontend_spa(full_path: str) -> FileResponse:
        """Serve built React SPA files while keeping unmatched /api/* routes returning 404."""
        if full_path == "api" or full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API endpoint not found.")
        if full_path:
            candidate = (_DIST_DIR / full_path).resolve()
            if candidate.is_relative_to(_DIST_ROOT) and candidate.is_file():
                return FileResponse(candidate)
        return FileResponse(_INDEX_HTML)
