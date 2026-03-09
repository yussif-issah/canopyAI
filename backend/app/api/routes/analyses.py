"""CanopyAI — Analyses Routes"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from typing import Optional
from datetime import datetime
from db.session import get_db
from models.models import Analysis, AreaOfInterest, User, AnalysisStatus
from core.security import get_current_user

router = APIRouter()


@router.get("")
async def list_analyses(
    area_id:  Optional[int] = None,
    status:   Optional[str] = None,
    limit:    int = 20,
    offset:   int = 0,
    db:       AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    filters = [AreaOfInterest.organization_id == current_user.organization_id]
    if area_id:
        filters.append(Analysis.area_id == area_id)
    if status:
        filters.append(Analysis.status == AnalysisStatus(status))

    result = await db.execute(
        select(Analysis)
        .join(AreaOfInterest)
        .where(and_(*filters))
        .order_by(Analysis.analysis_date.desc())
        .limit(limit).offset(offset)
    )
    analyses = result.scalars().all()
    return [_analysis_dict(a) for a in analyses]


@router.get("/{analysis_id}")
async def get_analysis(
    analysis_id:  int,
    db:           AsyncSession = Depends(get_db),
    current_user: User         = Depends(get_current_user),
):
    result = await db.execute(
        select(Analysis)
        .join(AreaOfInterest)
        .where(
            and_(
                Analysis.id == analysis_id,
                AreaOfInterest.organization_id == current_user.organization_id,
            )
        )
    )
    analysis = result.scalar_one_or_none()
    if not analysis:
        raise HTTPException(status_code=404, detail="Analysis not found")
    return _analysis_dict(analysis)


def _analysis_dict(a: Analysis) -> dict:
    return {
        "id":                    a.id,
        "area_id":               a.area_id,
        "analysis_date":         a.analysis_date.isoformat(),
        "status":                a.status.value,
        "satellite":             a.satellite,
        "image_id":              a.image_id,
        "cloud_cover_pct":       a.cloud_cover_pct,
        "forest_ha":             a.forest_ha,
        "degraded_forest_ha":    a.degraded_forest_ha,
        "agriculture_ha":        a.agriculture_ha,
        "urban_ha":              a.urban_ha,
        "water_ha":              a.water_ha,
        "bare_soil_ha":          a.bare_soil_ha,
        "forest_cover_pct":      a.forest_cover_pct,
        "forest_change_ha":      a.forest_change_ha,
        "forest_change_pct":     a.forest_change_pct,
        "deforestation_ha":      a.deforestation_ha,
        "degradation_ha":        a.degradation_ha,
        "new_deforestation_geojson": a.new_deforestation_geojson,
        "ndvi_mean":             a.ndvi_mean,
        "ndvi_min":              a.ndvi_min,
        "evi_mean":              a.evi_mean,
        "nbr_mean":              a.nbr_mean,
        "risk_level":            a.risk_level,
        "risk_score":            a.risk_score,
        "predicted_loss_30d_ha": a.predicted_loss_30d_ha,
        "predicted_loss_90d_ha": a.predicted_loss_90d_ha,
        "confidence_score":      a.confidence_score,
        "model_version":         a.model_version,
        "processing_time_s":     a.processing_time_s,
        "classified_image_url":  a.classified_image_url,
        "change_map_url":        a.change_map_url,
        "created_at":            a.created_at.isoformat() if a.created_at else None,
    }
