"""Application configuration loaded from environment and workspace defaults."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[2]
BACKEND_DIR = Path(__file__).resolve().parents[1]


def _default_encryption_key_path() -> str:
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        return str(Path(local_app_data) / "business-twin-ai" / "demo.key")
    return str(Path.home() / ".business-twin-ai" / "demo.key")


class Settings(BaseSettings):
    """Typed application settings."""

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    app_host: str = "127.0.0.1"
    app_port: int = 8000
    frontend_origin: str = "http://127.0.0.1:5173"
    cors_origins: str = "http://127.0.0.1:5173,http://localhost:5173"
    database_url: str = (
        f"sqlite:///{(BACKEND_DIR / 'data' / 'generated' / 'business_twin.db').as_posix()}"
    )
    encryption_key_path: str = Field(default_factory=_default_encryption_key_path)

    demo_seed: int = 20261215
    demo_as_of_date: str = "2026-12-15"
    retention_demo_records_days: int = 30
    retention_security_logs_days: int = 90
    session_ttl_hours: int = 12
    cookie_secure: bool = False
    cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    allow_hosted_demo_reset: bool = False

    model_artifact_path: str = str(BACKEND_DIR / "artifacts" / "models" / "demand_model_v1.joblib")
    model_metrics_path: str = str(BACKEND_DIR / "artifacts" / "metrics" / "evaluation_v1.json")
    frontend_dist_dir: str = str(ROOT_DIR / "frontend" / "dist")

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_loopback_host(self) -> bool:
        return self.app_host in {"127.0.0.1", "localhost", "::1"}

    @property
    def allow_demo_mode(self) -> bool:
        return (
            self.app_env.lower() == "development" and self.is_loopback_host
        ) or self.allow_hosted_demo_reset


@lru_cache
def get_settings() -> Settings:
    return Settings()
