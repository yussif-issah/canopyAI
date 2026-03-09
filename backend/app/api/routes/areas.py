"""
CanopyAI — Areas of Interest Routes
Create, read, update, delete monitored geographic areas
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from typing import Optional, List
from pydantic import BaseModel
from datetime import datetime

from db.session import get_db
from models.models import AreaOfInterest, Organization, User, SubscriptionPlan
from core.security import get_current_user
from core.config import PLAN_LIMITS
from tasks.worker import run_area_analysis

router = APIRouter()


# ─── SCHEMAS ──────────────────────────────
class AreaCreate(BaseModel):
    name:                    str
    description:             Optional[str] = None
    geometry_geojson:        dict          # GeoJSON Polygon
    color:                   str = "#4ade80"
    monitoring_active:       bool = True
    analysis_frequency_days: int = 5
    change_threshold_ha:     Optional[float] = None

class AreaUpdate(BaseModel):
    name:                    Optional[str] = None
    description:             Optional[str] = None
    color:                   Optional[str] = None
    monitoring_active:       Optional[bool] = None
    change_threshold_ha:     Optional[float] = None
    analysis_frequency_days: Optional[int] = None


# ─── HELPERS ──────────────────────────────
def geojson_to_wkt(geojson: dict) -> str:
    """Convert GeoJSON polygon to WKT for PostGIS."""
    from shapely.geometry import shape
    return shape(geojson).wkt

def compute_area_ha(geojson: dict) -> float:
    """Compute area in hectares from GeoJSON polygon."""
    from shapely.geometry import shape
    import pyproj
    from functools import partial
    s = shape(geojson)
    # Project to equal-area for accurate area calculation
    proj = pyproj.Transformer.from_crs("EPSG:4326", "EPSG:6933", always_xy=True)
    from shapely.ops import transform
    projected = transform(proj.transform, s)
    return projected.area / 10000  # m² to ha

def get_centroid(geojson: dict):
    from shapely.geometry import shape
    s = shape(geojson)
    c = s.centroid
    return c.y, c.x  # lat, lon


# ─── LIST AREAS ───────────────────────────
@router.get("")
async def list_areas(
    db:           AsyncSession = Depends(get_db),
    current_user: User         = Depends(get_current_user),
):
    result = await db.execute(
        select(AreaOfInterest).where(
            AreaOfInterest.organization_id == current_user.organization_id
        ).order_by(AreaOfInterest.created_at.desc())
    )
    areas = result.scalars().all()
    return [_area_to_dict(a) for a in areas]


# ─── GET AREA ─────────────────────────────
@router.get("/{area_id}")
async def get_area(
    area_id:      int,
    db:           AsyncSession = Depends(get_db),
    current_user: User         = Depends(get_current_user),
):
    area = await db.get(AreaOfInterest, area_id)
    if not area or area.organization_id != current_user.organization_id:
        raise HTTPException(status_code=404, detail="Area not found")
    return _area_to_dict(area)


# ─── CREATE AREA ──────────────────────────
@router.post("", status_code=201)
async def create_area(
    data:         AreaCreate,
    db:           AsyncSession = Depends(get_db),
    current_user: User         = Depends(get_current_user),
):
    org = await db.get(Organization, current_user.organization_id)
    if not org:
        raise HTTPException(status_code=403, detail="No organization found")

    # Check plan limits
    plan_limits = PLAN_LIMITS.get(org.subscription_plan.value, PLAN_LIMITS["starter"])
    max_areas   = plan_limits["max_areas"]

    if max_areas != -1:
        result = await db.execute(
            select(AreaOfInterest).where(
                AreaOfInterest.organization_id == org.id
            )
        )
        current_count = len(result.scalars().all())
        if current_count >= max_areas:
            raise HTTPException(
                status_code=403,
                detail=f"Your plan allows {max_areas} areas. Upgrade to add more."
            )

    # Validate GeoJSON
    if data.geometry_geojson.get("type") != "Polygon":
        raise HTTPException(status_code=400, detail="Geometry must be a GeoJSON Polygon")

    # Compute derived fields
    try:
        area_ha   = compute_area_ha(data.geometry_geojson)
        lat, lon  = get_centroid(data.geometry_geojson)
        wkt       = geojson_to_wkt(data.geometry_geojson)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid geometry: {e}")

    area = AreaOfInterest(
        name=data.name,
        description=data.description,
        geometry=f"SRID=4326;{wkt}",
        center_lat=lat,
        center_lon=lon,
        area_ha=round(area_ha, 2),
        color=data.color,
        monitoring_active=data.monitoring_active,
        analysis_frequency_days=data.analysis_frequency_days,
        change_threshold_ha=data.change_threshold_ha,
        baseline_date=datetime.utcnow(),
        organization_id=current_user.organization_id,
        created_by_id=current_user.id,
    )
    db.add(area)
    await db.commit()
    await db.refresh(area)

    # Queue initial analysis immediately
    if area.monitoring_active:
        run_area_analysis.apply_async(
            args=[area.id],
            queue="analysis",
            countdown=10,
        )

    return _area_to_dict(area)


# ─── UPDATE AREA ──────────────────────────
@router.patch("/{area_id}")
async def update_area(
    area_id:      int,
    data:         AreaUpdate,
    db:           AsyncSession = Depends(get_db),
    current_user: User         = Depends(get_current_user),
):
    area = await db.get(AreaOfInterest, area_id)
    if not area or area.organization_id != current_user.organization_id:
        raise HTTPException(status_code=404, detail="Area not found")

    for field, value in data.model_dump(exclude_none=True).items():
        setattr(area, field, value)

    await db.commit()
    await db.refresh(area)
    return _area_to_dict(area)


# ─── DELETE AREA ──────────────────────────
@router.delete("/{area_id}", status_code=204)
async def delete_area(
    area_id:      int,
    db:           AsyncSession = Depends(get_db),
    current_user: User         = Depends(get_current_user),
):
    area = await db.get(AreaOfInterest, area_id)
    if not area or area.organization_id != current_user.organization_id:
        raise HTTPException(status_code=404, detail="Area not found")
    await db.delete(area)
    await db.commit()


# ─── TRIGGER MANUAL ANALYSIS ──────────────
@router.post("/{area_id}/analyze")
async def trigger_analysis(
    area_id:      int,
    db:           AsyncSession = Depends(get_db),
    current_user: User         = Depends(get_current_user),
):
    area = await db.get(AreaOfInterest, area_id)
    if not area or area.organization_id != current_user.organization_id:
        raise HTTPException(status_code=404, detail="Area not found")

    task = run_area_analysis.apply_async(
        args=[area_id],
        queue="analysis",
    )
    return {"task_id": task.id, "area_id": area_id, "status": "queued"}


# ─── GET AREA ANALYSES ────────────────────
@router.get("/{area_id}/analyses")
async def get_area_analyses(
    area_id:      int,
    limit:        int = 20,
    db:           AsyncSession = Depends(get_db),
    current_user: User         = Depends(get_current_user),
):
    from app.models.models import Analysis
    area = await db.get(AreaOfInterest, area_id)
    if not area or area.organization_id != current_user.organization_id:
        raise HTTPException(status_code=404, detail="Area not found")

    result = await db.execute(
        select(Analysis)
        .where(Analysis.area_id == area_id)
        .order_by(Analysis.analysis_date.desc())
        .limit(limit)
    )
    analyses = result.scalars().all()
    return [_analysis_to_dict(a) for a in analyses]


# ─── SERIALIZERS ──────────────────────────
def _area_to_dict(area: AreaOfInterest) -> dict:
    return {
        "id":                     area.id,
        "name":                   area.name,
        "description":            area.description,
        "color":                  area.color,
        "center_lat":             area.center_lat,
        "center_lon":             area.center_lon,
        "area_ha":                area.area_ha,
        "country":                area.country,
        "region":                 area.region,
        "monitoring_active":      area.monitoring_active,
        "analysis_frequency_days": area.analysis_frequency_days,
        "change_threshold_ha":    area.change_threshold_ha,
        "last_analysis_at":       area.last_analysis_at.isoformat() if area.last_analysis_at else None,
        "current_forest_cover_pct": area.current_forest_cover_pct,
        "current_risk_level":     area.current_risk_level,
        "baseline_date":          area.baseline_date.isoformat() if area.baseline_date else None,
        "created_at":             area.created_at.isoformat() if area.created_at else None,
    }


def _analysis_to_dict(a) -> dict:
    return {
        "id":                    a.id,
        "area_id":               a.area_id,
        "analysis_date":         a.analysis_date.isoformat(),
        "status":                a.status.value,
        "forest_cover_pct":      a.forest_cover_pct,
        "forest_ha":             a.forest_ha,
        "degraded_forest_ha":    a.degraded_forest_ha,
        "agriculture_ha":        a.agriculture_ha,
        "urban_ha":              a.urban_ha,
        "water_ha":              a.water_ha,
        "bare_soil_ha":          a.bare_soil_ha,
        "forest_change_ha":      a.forest_change_ha,
        "forest_change_pct":     a.forest_change_pct,
        "deforestation_ha":      a.deforestation_ha,
        "degradation_ha":        a.degradation_ha,
        "ndvi_mean":             a.ndvi_mean,
        "evi_mean":              a.evi_mean,
        "risk_level":            a.risk_level,
        "risk_score":            a.risk_score,
        "predicted_loss_30d_ha": a.predicted_loss_30d_ha,
        "predicted_loss_90d_ha": a.predicted_loss_90d_ha,
        "confidence_score":      a.confidence_score,
        "model_version":         a.model_version,
        "cloud_cover_pct":       a.cloud_cover_pct,
        "satellite":             a.satellite,
    }
