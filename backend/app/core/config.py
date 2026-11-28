"""Application configuration for ImpactGuard AI."""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import List


def _parse_csv(raw: str) -> List[str]:
    return [item.strip() for item in raw.split(",") if item.strip()]


class Settings:
    """Centralized, environment-driven settings with safe local defaults."""

    APP_NAME: str = "ImpactGuard AI"
    APP_VERSION: str = "1.0.0"
    ENV: str = os.getenv("IMPACTGUARD_ENV", "development")
    HOST: str = os.getenv("IMPACTGUARD_HOST", "127.0.0.1")
    PORT: int = int(os.getenv("IMPACTGUARD_PORT", "8000"))

    BACKEND_DIR: Path = Path(__file__).resolve().parents[2]
    REPO_ROOT: Path = Path(__file__).resolve().parents[3]
    DATA_DIR: Path = Path(os.getenv("IMPACTGUARD_DATA_DIR", str(BACKEND_DIR / "data")))

    DATABASE_URL: str = os.getenv(
        "IMPACTGUARD_DATABASE_URL",
        f"sqlite:///{(DATA_DIR / 'impactguard.db').as_posix()}",
    )

    CORS_ORIGINS: List[str] = _parse_csv(
        os.getenv(
            "IMPACTGUARD_CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173",
        )
    )

    MAX_FILE_BYTES: int = int(os.getenv("IMPACTGUARD_MAX_FILE_BYTES", str(512 * 1024)))
    MAX_SCAN_FILES: int = int(os.getenv("IMPACTGUARD_MAX_SCAN_FILES", "2500"))
    COMMAND_TIMEOUT_SECONDS: int = int(
        os.getenv("IMPACTGUARD_COMMAND_TIMEOUT_SECONDS", "60")
    )

    WORKTREE_ROOT: Path = Path(
        os.getenv(
            "IMPACTGUARD_WORKTREE_ROOT",
            str(DATA_DIR / "repair_workspaces"),
        )
    )
    UPLOAD_ROOT: Path = Path(
        os.getenv(
            "IMPACTGUARD_UPLOAD_ROOT",
            str(DATA_DIR / "uploaded_projects"),
        )
    )

    # Optional LLM configuration - never exposed to frontend
    LLM_API_KEY: str | None = os.getenv("IMPACTGUARD_LLM_API_KEY") or None
    LLM_BASE_URL: str = os.getenv(
        "IMPACTGUARD_LLM_BASE_URL", "https://api.openai.com/v1"
    )
    LLM_MODEL: str = os.getenv("IMPACTGUARD_LLM_MODEL", "gpt-4o-mini")

    @property
    def llm_configured(self) -> bool:
        return bool(self.LLM_API_KEY and self.LLM_API_KEY.strip())


settings = Settings()


def configure_logging() -> logging.Logger:
    """Configure structured backend logging."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    return logging.getLogger("impactguard")
