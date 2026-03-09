"""CanopyAI — Dashboard Route"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func
from datetime import datetime, timedelta
from db.session import get_db
from models.models import (
    AreaOfInterest, Analysis, Alert, User,
    AlertStatus, AnalysisStatus
)
from core.security import get_current_user

router = APIRouter()


@router.get("")
async def get_dashboard(
    db:           AsyncSession = Depends(get_db),
    current_user: User         = Depends(get_current_user),
):
    """Returns all data needed for the main dashboard view."""
    org_id = current_user.organization_id
    now    = datetime.utcnow()
    thirty_days_ago = now - timedelta(days=30)

    # ── Areas ──
    areas_result = await db.execute(
        select(AreaOfInterest).where(AreaOfInterest.organization_id == org_id)
    )
    areas = areas_result.scalars().all()

    # ── Active alerts ──
    active_alerts_result = await db.execute(
        select(Alert).where(
            and_(
                Alert.organization_id == org_id,
                Alert.status == AlertStatus.ACTIVE,
            )
        ).order_by(Alert.created_at.desc()).limit(10)
    )
    active_alerts = active_alerts_result.scalars().all()

    # ── Recent analyses (30 days) ──
    analyses_result = await db.execute(
        select(Analysis)
        .join(AreaOfInterest)
        .where(
            and_(
                AreaOfInterest.organization_id == org_id,
                Analysis.analysis_date >= thirty_days_ago,
                Analysis.status == AnalysisStatus.COMPLETED,
            )
        )
        .order_by(Analysis.analysis_date.desc())
        .limit(50)
    )
    recent_analyses = analyses_result.scalars().all()

    # ── Aggregate stats ──
    total_area_ha      = sum(a.area_ha or 0 for a in areas)
    total_defor_30d    = sum(a.deforestation_ha or 0 for a in recent_analyses)
    avg_forest_cover   = 0.0
    if areas:
        covers = [a.current_forest_cover_pct for a in areas if a.current_forest_cover_pct]
        avg_forest_cover = round(sum(covers) / len(covers), 1) if covers else 0.0

    critical_areas = [a for a in areas if a.current_risk_level in ("critical", "high")]

    # ── Forest cover trend (last 30 days) ──
    trend = _build_trend(recent_analyses, areas)

    return {
        "stats": {
            "total_areas":         len(areas),
            "total_area_ha":       round(total_area_ha, 1),
            "active_alerts":       len(active_alerts),
            "deforestation_30d_ha": round(total_defor_30d, 2),
            "avg_forest_cover_pct": avg_forest_cover,
            "critical_areas":      len(critical_areas),
            "analyses_30d":        len(recent_analyses),
        },
        "areas":           [_area_summary(a) for a in areas],
        "active_alerts":   [_alert_summary(al) for al in active_alerts],
        "trend":           trend,
    }


def _area_summary(a: AreaOfInterest) -> dict:
    return {
        "id":               a.id,
        "name":             a.name,
        "color":            a.color,
        "area_ha":          a.area_ha,
        "center_lat":       a.center_lat,
        "center_lon":       a.center_lon,
        "forest_cover_pct": a.current_forest_cover_pct,
        "risk_level":       a.current_risk_level,
        "last_analysis_at": a.last_analysis_at.isoformat() if a.last_analysis_at else None,
        "monitoring_active": a.monitoring_active,
    }


def _alert_summary(al: Alert) -> dict:
    return {
        "id":         al.id,
        "title":      al.title,
        "severity":   al.severity.value,
        "area_id":    al.area_id,
        "change_ha":  al.change_ha,
        "change_type": al.change_type,
        "created_at": al.created_at.isoformat() if al.created_at else None,
    }


def _build_trend(analyses, areas) -> list:
    """Build daily forest cover trend data."""
    from collections import defaultdict
    import statistics

    date_data = defaultdict(list)
    for a in analyses:
        if a.forest_cover_pct:
            date_str = a.analysis_date.strftime("%Y-%m-%d")
            date_data[date_str].append(a.forest_cover_pct)

    return [
        {
            "date":  date,
            "value": round(statistics.mean(values), 1),
        }
        for date, values in sorted(date_data.items())
    ]
