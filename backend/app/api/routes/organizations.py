"""CanopyAI — Organizations Routes"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional
from pydantic import BaseModel
from db.session import get_db
from models.models import Organization, User, NotificationConfig, NotificationChannel
from core.security import get_current_user, require_admin
import secrets

router = APIRouter()


class OrgUpdate(BaseModel):
    name:               Optional[str] = None
    description:        Optional[str] = None
    website:            Optional[str] = None
    brand_primary_color: Optional[str] = None


class NotifConfigCreate(BaseModel):
    channel:          str
    email_addresses:  Optional[list] = None
    phone_numbers:    Optional[list] = None
    slack_webhook_url: Optional[str] = None
    webhook_url:      Optional[str] = None
    alert_severities: list = ["critical", "warning"]


@router.get("/me")
async def get_my_org(
    db:           AsyncSession = Depends(get_db),
    current_user: User         = Depends(get_current_user),
):
    org = await db.get(Organization, current_user.organization_id)
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")
    return _org_dict(org)


@router.patch("/me")
async def update_my_org(
    data:         OrgUpdate,
    db:           AsyncSession = Depends(get_db),
    current_user: User         = Depends(require_admin),
):
    org = await db.get(Organization, current_user.organization_id)
    for field, value in data.model_dump(exclude_none=True).items():
        setattr(org, field, value)
    await db.commit()
    return _org_dict(org)


@router.post("/me/api-key")
async def regenerate_api_key(
    db:           AsyncSession = Depends(get_db),
    current_user: User         = Depends(require_admin),
):
    org = await db.get(Organization, current_user.organization_id)
    org.api_key = secrets.token_urlsafe(32)
    await db.commit()
    return {"api_key": org.api_key}


@router.get("/me/notifications")
async def list_notification_configs(
    db:           AsyncSession = Depends(get_db),
    current_user: User         = Depends(get_current_user),
):
    from sqlalchemy import select
    result = await db.execute(
        select(NotificationConfig).where(
            NotificationConfig.organization_id == current_user.organization_id
        )
    )
    configs = result.scalars().all()
    return [_notif_dict(c) for c in configs]


@router.post("/me/notifications", status_code=201)
async def create_notification_config(
    data:         NotifConfigCreate,
    db:           AsyncSession = Depends(get_db),
    current_user: User         = Depends(require_admin),
):
    config = NotificationConfig(
        organization_id=current_user.organization_id,
        channel=NotificationChannel(data.channel),
        email_addresses=data.email_addresses,
        phone_numbers=data.phone_numbers,
        slack_webhook_url=data.slack_webhook_url,
        webhook_url=data.webhook_url,
        alert_severities=data.alert_severities,
    )
    db.add(config)
    await db.commit()
    await db.refresh(config)
    return _notif_dict(config)


@router.delete("/me/notifications/{config_id}", status_code=204)
async def delete_notification_config(
    config_id:    int,
    db:           AsyncSession = Depends(get_db),
    current_user: User         = Depends(require_admin),
):
    config = await db.get(NotificationConfig, config_id)
    if not config or config.organization_id != current_user.organization_id:
        raise HTTPException(status_code=404, detail="Config not found")
    await db.delete(config)
    await db.commit()


def _org_dict(org: Organization) -> dict:
    return {
        "id":                  org.id,
        "name":                org.name,
        "slug":                org.slug,
        "description":         org.description,
        "org_type":            org.org_type,
        "subscription_plan":   org.subscription_plan.value,
        "subscription_active": org.subscription_active,
        "api_key_set":         bool(org.api_key),
        "brand_primary_color": org.brand_primary_color,
        "created_at":          org.created_at.isoformat() if org.created_at else None,
    }


def _notif_dict(c: NotificationConfig) -> dict:
    return {
        "id":               c.id,
        "channel":          c.channel.value,
        "is_active":        c.is_active,
        "email_addresses":  c.email_addresses,
        "phone_numbers":    c.phone_numbers,
        "slack_webhook_url": bool(c.slack_webhook_url),
        "webhook_url":      bool(c.webhook_url),
        "alert_severities": c.alert_severities,
    }
