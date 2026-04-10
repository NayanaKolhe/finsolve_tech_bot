# FinBot FastAPI application entry point.

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import settings


# Logging
logging.basicConfig(
    level=logging.DEBUG if settings.DEBUG else logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("finbot")


# Lifespan (startup / shutdown)
@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator:
    """
    Application startup: create DB tables if they don't exist.
    Application shutdown: nothing to do for now.
    """
    logger.info("FinBot API starting up...")

    try:
        from app.database import create_tables
        create_tables()
        logger.info("Database tables verified / created.")
    except Exception as exc:
        logger.error("Database initialisation error: %s", exc)

    yield  # Application runs here

    logger.info("FinBot API shutting down.")


# App instance
app = FastAPI(
    title="FinBot API",
    description=(
        "Advanced RAG Q&A assistant for FinSolve Technologies with "
        "Role-Based Access Control (RBAC), semantic routing, and guardrails."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)


# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Global exception handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.error(
        "Unhandled exception on %s %s: %s",
        request.method,
        request.url.path,
        exc,
        exc_info=True,
    )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "detail": "An internal server error occurred. Please try again later.",
            "path": str(request.url.path),
        },
    )


# Routers
from app.routers.auth import router as auth_router
from app.routers.chat import router as chat_router
from app.routers.admin import router as admin_router
from app.routers.documents import router as documents_router
from app.routers.eval import router as eval_router

app.include_router(auth_router)
app.include_router(chat_router)
app.include_router(documents_router)
app.include_router(admin_router)
app.include_router(eval_router)


# Health check


@app.get(
    "/",
    tags=["Health"],
    summary="Health check",
)
async def root() -> dict:
    """Return service health status."""
    return {
        "status": "healthy",
        "service": "FinBot API",
        "version": "1.0.0",
        "environment": settings.APP_ENV,
    }


@app.get(
    "/health",
    tags=["Health"],
    summary="Detailed health check",
)
async def health_check() -> dict:
    """Return detailed health information including dependency status."""
    db_ok = False
    qdrant_ok = False

    try:
        import mysql.connector
        conn = mysql.connector.connect(
            host=settings.DB_HOST,
            port=settings.DB_PORT,
            user=settings.DB_USER,
            password=settings.DB_PASSWORD,
            database=settings.DB_NAME,
            charset="utf8mb4",
        )
        cursor = conn.cursor()
        cursor.execute("SELECT 1")
        cursor.fetchone()
        cursor.close()
        conn.close()
        db_ok = True
    except Exception as exc:
        logger.warning("DB health check failed: %s", exc)

    try:
        from app.services.ingestion_service import _get_qdrant_client
        _get_qdrant_client().get_collections()
        qdrant_ok = True
    except Exception as exc:
        logger.warning("Qdrant health check failed: %s", exc)

    overall = "healthy" if (db_ok and qdrant_ok) else "degraded"

    return {
        "status": overall,
        "service": "FinBot API",
        "dependencies": {
            "database": "ok" if db_ok else "unavailable",
            "qdrant": "ok" if qdrant_ok else "unavailable",
        },
    }
