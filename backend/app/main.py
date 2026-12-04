"""FastAPI application entry point with MongoDB startup seeding, OpenAPI docs, and correlation-ID error handling."""

import logging
import uuid
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.database import get_database, get_mongo_client
from app.routers import admin, auth, jobs, recruiter, resumes
from app.seed import seed_database

logger = logging.getLogger(__name__)
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Verify MongoDB connectivity, create indexes, and seed baseline data on startup."""
    client = get_mongo_client()
    client.admin.command("ping")
    db = get_database()
    seed_database(db)
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="REST API for AI-Based Resume Analyzer and Job Matcher (SRS v1.1 - MongoDB)",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)

origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
if settings.frontend_host:
    host = settings.frontend_host.strip().removeprefix("https://").removeprefix("http://").rstrip("/")
    if host:
        origins.append(f"https://{host}")
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def correlation_id_and_error_middleware(request: Request, call_next):
    """Attach correlation ID and catch unhandled exceptions gracefully (Section 8.4)."""
    corr_id = request.headers.get("X-Correlation-ID") or uuid.uuid4().hex[:12]
    request.state.correlation_id = corr_id
    try:
        response = await call_next(request)
        response.headers["X-Correlation-ID"] = corr_id
        return response
    except Exception:
        logger.exception("Unhandled error [correlation_id=%s]", corr_id)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "detail": "An internal error occurred. Please contact support with the correlation ID.",
                "correlation_id": corr_id,
            },
            headers={"X-Correlation-ID": corr_id},
        )


@app.get("/api/health", tags=["Health"])
def health_check():
    """Health probe endpoint verifying MongoDB ping."""
    get_mongo_client().admin.command("ping")
    return {"status": "ok", "database": "mongodb", "version": settings.app_version}


app.include_router(auth.router, prefix=settings.api_prefix)
app.include_router(resumes.router, prefix=settings.api_prefix)
app.include_router(jobs.router, prefix=settings.api_prefix)
app.include_router(recruiter.router, prefix=settings.api_prefix)
app.include_router(admin.router, prefix=settings.api_prefix)
