"""
CanopyAI — Alerts Routes
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from typing import Optional
from pydantic import BaseModel
from db.session import get_db
from models.models import Alert, User, AlertStatus, AlertSeverity
from core.security import get_current_user
from services.alert_service import AlertService

router = APIRouter()


class AcknowledgeRequest(BaseModel):
    notes: Optional[str] = None


@router.get("")
async def list_alerts(
    status:       Optional[str] = None,
    severity:     Optional[str] = None,
    area_id:      Optional[int] = None,
    limit:        int = 50,
    offset:       int = 0,
    db:           AsyncSession = Depends(get_db),
    current_user: User         = Depends(get_current_user),
):
    filters = [Alert.organization_id == current_user.organization_id]
    if status:
        filters.append(Alert.status == AlertStatus(status))
    if severity:
        filters.append(Alert.severity == AlertSeverity(severity))
    if area_id:
        filters.append(Alert.area_id == area_id)

    result = await db.execute(
        select(Alert).where(and_(*filters))
        .order_by(Alert.created_at.desc())
        .limit(limit).offset(offset)
    )
    alerts = result.scalars().all()
    return [_alert_dict(a) for a in alerts]


@router.get("/{alert_id}")
async def get_alert(
    alert_id:     int,
    db:           AsyncSession = Depends(get_db),
    current_user: User         = Depends(get_current_user),
):
    alert = await db.get(Alert, alert_id)
    if not alert or alert.organization_id != current_user.organization_id:
        raise HTTPException(status_code=404, detail="Alert not found")
    return _alert_dict(alert)


@router.post("/{alert_id}/acknowledge")
async def acknowledge_alert(
    alert_id:     int,
    data:         AcknowledgeRequest,
    db:           AsyncSession = Depends(get_db),
    current_user: User         = Depends(get_current_user),
):
    alert = await db.get(Alert, alert_id)
    if not alert or alert.organization_id != current_user.organization_id:
        raise HTTPException(status_code=404, detail="Alert not found")
    updated = await AlertService.acknowledge_alert(db, alert_id, current_user.id, data.notes)
    return _alert_dict(updated)


@router.post("/{alert_id}/resolve")
async def resolve_alert(
    alert_id:     int,
    data:         AcknowledgeRequest,
    db:           AsyncSession = Depends(get_db),
    current_user: User         = Depends(get_current_user),
):
    alert = await db.get(Alert, alert_id)
    if not alert or alert.organization_id != current_user.organization_id:
        raise HTTPException(status_code=404, detail="Alert not found")
    updated = await AlertService.resolve_alert(db, alert_id, current_user.id, data.notes)
    return _alert_dict(updated)


def _alert_dict(a: Alert) -> dict:
    return {
        "id":              a.id,
        "area_id":         a.area_id,
        "analysis_id":     a.analysis_id,
        "title":           a.title,
        "description":     a.description,
        "severity":        a.severity.value,
        "status":          a.status.value,
        "change_ha":       a.change_ha,
        "change_type":     a.change_type,
        "affected_geojson": a.affected_geojson,
        "thumbnail_url":   a.thumbnail_url,
        "acknowledged_at": a.acknowledged_at.isoformat() if a.acknowledged_at else None,
        "resolved_at":     a.resolved_at.isoformat() if a.resolved_at else None,
        "resolution_notes": a.resolution_notes,
        "notifications_sent": a.notifications_sent,
        "created_at":      a.created_at.isoformat() if a.created_at else None,
    }
