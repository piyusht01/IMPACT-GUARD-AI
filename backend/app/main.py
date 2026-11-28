"""ImpactGuard AI FastAPI entrypoint."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import router
from app.core.config import configure_logging, settings
from app.core.security import SecurityValidationError
from app.database.session import init_db

logger = configure_logging()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    logger.info("Initializing ImpactGuard AI database and workspaces...")
    init_db()
    yield
    logger.info("Shutting down ImpactGuard AI backend.")


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "Pre-change dependency intelligence, change-impact prediction, runtime monitoring, "
        "isolated automated repair, verification, and human approval API."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)


@app.exception_handler(SecurityValidationError)
async def security_exception_handler(
    _request: Request, exc: SecurityValidationError
) -> JSONResponse:
    return JSONResponse(status_code=400, content={"detail": str(exc)})


app.include_router(router)
