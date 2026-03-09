"""
CanopyAI — Main FastAPI Application
"""
import sentry_sdk
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from contextlib import asynccontextmanager
from loguru import logger

from core.config import settings
from db.session import engine
from db.base import Base
from api.routes import (
    auth, users, organizations, areas,
    analyses, alerts, reports, webhooks,
    billing, dashboard
)


# ─── SENTRY ──────────────────────────────
if settings.SENTRY_DSN:
    sentry_sdk.init(
        dsn=settings.SENTRY_DSN,
        traces_sample_rate=0.1,
        environment=settings.APP_ENV
    )


# ─── LIFESPAN ────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("🌿 CanopyAI starting up...")
    # Initialize GEE on startup
    from services.satellite_service import SatelliteService
    await SatelliteService.initialize_gee()
    logger.info("🛰️  Google Earth Engine initialized")
    yield
    logger.info("CanopyAI shutting down...")


# ─── APP ─────────────────────────────────
app = FastAPI(
    title="CanopyAI API",
    description="Satellite forest intelligence platform",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan
)

# ─── MIDDLEWARE ───────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(GZipMiddleware, minimum_size=1000)

# ─── ROUTES ──────────────────────────────
app.include_router(auth.router,          prefix="/api/v1/auth",          tags=["Auth"])
app.include_router(users.router,         prefix="/api/v1/users",         tags=["Users"])
app.include_router(organizations.router, prefix="/api/v1/organizations", tags=["Organizations"])
app.include_router(areas.router,         prefix="/api/v1/areas",         tags=["Areas of Interest"])
app.include_router(analyses.router,      prefix="/api/v1/analyses",      tags=["Analyses"])
app.include_router(alerts.router,        prefix="/api/v1/alerts",        tags=["Alerts"])
app.include_router(reports.router,       prefix="/api/v1/reports",       tags=["Reports"])
app.include_router(dashboard.router,     prefix="/api/v1/dashboard",     tags=["Dashboard"])
app.include_router(billing.router,       prefix="/api/v1/billing",       tags=["Billing"])
app.include_router(webhooks.router,      prefix="/api/v1/webhooks",      tags=["Webhooks"])


@app.get("/health", tags=["Health"])
async def health_check():
    return {"status": "healthy", "service": "CanopyAI API"}
