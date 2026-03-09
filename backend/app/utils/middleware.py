"""
CanopyAI — Middleware & API Key Authentication
Rate limiting, API key validation, request logging
"""
import time
from typing import Optional
from fastapi import Request, HTTPException
from fastapi.security import APIKeyHeader
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from loguru import logger

from app.models.models import Organization
from app.core.config import PLAN_LIMITS


api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


async def get_org_from_api_key(
    api_key: Optional[str],
    db: AsyncSession,
) -> Optional[Organization]:
    """Validate API key and return the organization."""
    if not api_key:
        return None
    result = await db.execute(
        select(Organization).where(
            Organization.api_key == api_key,
            Organization.is_active == True,
            Organization.subscription_active == True,
        )
    )
    return result.scalar_one_or_none()


async def require_api_access(
    api_key: Optional[str],
    db: AsyncSession,
) -> Organization:
    """Require valid API key with API access plan."""
    org = await get_org_from_api_key(api_key, db)
    if not org:
        raise HTTPException(status_code=401, detail="Invalid or missing API key")

    plan  = org.subscription_plan.value
    limits = PLAN_LIMITS.get(plan, {})
    if not limits.get("api_access", False):
        raise HTTPException(
            status_code=403,
            detail="API access requires Professional or Enterprise plan"
        )
    return org


class RequestLogger:
    """Simple request logging middleware."""

    async def __call__(self, request: Request, call_next):
        start    = time.time()
        response = await call_next(request)
        duration = round((time.time() - start) * 1000, 2)

        logger.info(
            f"{request.method} {request.url.path} "
            f"→ {response.status_code} [{duration}ms]"
        )
        return response


def paginate(query, page: int = 1, per_page: int = 20):
    """Apply pagination to a SQLAlchemy query."""
    offset = (page - 1) * per_page
    return query.offset(offset).limit(per_page)
