"""
CanopyAI — Analysis Service
Orchestrates the full pipeline: satellite data → GAT model → results → alerts
"""
import numpy as np
from datetime import datetime, timedelta
from typing import Optional, Dict
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from loguru import logger

from models.models import (
    Analysis, AreaOfInterest, Alert, Organization,
    AnalysisStatus, AlertSeverity, AlertStatus
)
from services.satellite_service import SatelliteService
from services.alert_service import AlertService
from core.config import settings
from ml.models.gat_model import ModelInferenceService


class AnalysisService:
    """
    Manages the full analysis pipeline for an area of interest.
    Called by Celery tasks on schedule.
    """

    @staticmethod
    async def run_analysis_for_area(
        db: AsyncSession,
        area_id: int,
        target_date: Optional[datetime] = None,
    ) -> Optional[Analysis]:
        """
        Main pipeline entry point.
        1. Fetch latest Sentinel-2 imagery
        2. Run GAT model for land cover + risk
        3. Compute change vs previous analysis
        4. Store results
        5. Fire alerts if thresholds exceeded
        """
        # ── Load area ──
        result = await db.execute(
            select(AreaOfInterest).where(AreaOfInterest.id == area_id)
        )
        area = result.scalar_one_or_none()
        if not area or not area.monitoring_active:
            logger.warning(f"Area {area_id} not found or monitoring inactive")
            return None

        logger.info(f"Starting analysis for area: {area.name} (id={area_id})")

        # ── Create analysis record ──
        analysis = Analysis(
            area_id=area_id,
            analysis_date=target_date or datetime.utcnow(),
            status=AnalysisStatus.PROCESSING,
        )
        db.add(analysis)
        await db.flush()

        try:
            # ── Step 1: Get satellite imagery ──
            geojson = AnalysisService._geometry_to_geojson(area.geometry)
            imagery = await SatelliteService.get_latest_imagery(
                geojson_polygon=geojson,
                date=target_date,
            )

            if not imagery:
                raise ValueError("No cloud-free imagery available")

            analysis.image_id       = imagery["image_id"]
            analysis.satellite      = "sentinel-2"
            analysis.cloud_cover_pct = imagery["cloud_cover_pct"]
            analysis.ndvi_mean      = imagery["ndvi_mean"]
            analysis.ndvi_min       = imagery["ndvi_min"]
            analysis.evi_mean       = imagery["evi_mean"]
            analysis.nbr_mean       = imagery["nbr_mean"]

            # ── Step 2: Run GAT model ──
            # Fetch a time series of imagery for temporal attention
            band_arrays = await AnalysisService._fetch_temporal_bands(
                geojson, target_date or datetime.utcnow(), area_ha=area.area_ha or 1000
            )

            if band_arrays:
                ml_results = ModelInferenceService.run_inference(
                    band_arrays=band_arrays,
                    area_ha=area.area_ha or 1000,
                )
            else:
                # Fallback to demo results
                ml_results = ModelInferenceService.generate_demo_inference(
                    area_ha=area.area_ha or 1000
                )

            # Store ML results
            lc = ml_results["land_cover_ha"]
            analysis.forest_ha              = lc.get("forest", 0)
            analysis.degraded_forest_ha     = lc.get("degraded_forest", 0)
            analysis.agriculture_ha         = lc.get("agriculture", 0)
            analysis.urban_ha               = lc.get("urban", 0)
            analysis.water_ha               = lc.get("water", 0)
            analysis.bare_soil_ha           = lc.get("bare_soil", 0)
            analysis.forest_cover_pct       = ml_results["forest_cover_pct"]
            analysis.risk_level             = ml_results["risk_level"]
            analysis.risk_score             = ml_results["risk_score"]
            analysis.predicted_loss_30d_ha  = ml_results["predicted_loss_30d_ha"]
            analysis.predicted_loss_90d_ha  = ml_results["predicted_loss_90d_ha"]
            analysis.confidence_score       = ml_results["confidence_score"]
            analysis.processing_time_s      = ml_results["processing_time_s"]
            analysis.model_version          = ml_results["model_version"]

            # ── Step 3: Change detection vs previous ──
            prev_analysis = await AnalysisService._get_previous_analysis(db, area_id, analysis.id)
            if prev_analysis and prev_analysis.forest_cover_pct:
                current_forest  = (analysis.forest_cover_pct / 100) * (area.area_ha or 1000)
                previous_forest = (prev_analysis.forest_cover_pct / 100) * (area.area_ha or 1000)
                forest_change   = current_forest - previous_forest

                analysis.forest_change_ha  = round(forest_change, 2)
                analysis.forest_change_pct = round(
                    (forest_change / previous_forest) * 100 if previous_forest > 0 else 0, 2
                )

                # Run pixel-level change detection
                change_data = await SatelliteService.compute_change_detection(
                    geojson_polygon=geojson,
                    baseline_image=None,
                    current_image=imagery.get("image_object"),
                    geometry=imagery.get("geometry"),
                )
                analysis.deforestation_ha        = change_data.get("deforestation_ha", 0)
                analysis.degradation_ha          = change_data.get("degradation_ha", 0)
                analysis.new_deforestation_geojson = change_data.get("deforested_geojson")
            else:
                # First analysis — no change data available
                analysis.forest_change_ha  = 0
                analysis.deforestation_ha  = 0
                analysis.degradation_ha    = 0

            analysis.status = AnalysisStatus.COMPLETED

            # ── Step 4: Update area current status ──
            area.last_analysis_at        = datetime.utcnow()
            area.current_forest_cover_pct = analysis.forest_cover_pct
            area.current_risk_level       = analysis.risk_level

            await db.flush()

            # ── Step 5: Check alert thresholds and fire alerts ──
            await AnalysisService._check_and_fire_alerts(db, area, analysis)

            await db.commit()
            logger.info(
                f"Analysis complete for {area.name}: "
                f"forest={analysis.forest_cover_pct}%, "
                f"risk={analysis.risk_level}, "
                f"deforestation={analysis.deforestation_ha}ha"
            )
            return analysis

        except Exception as e:
            logger.error(f"Analysis failed for area {area_id}: {e}")
            analysis.status        = AnalysisStatus.FAILED
            analysis.error_message = str(e)
            await db.commit()
            return analysis

    @staticmethod
    async def _check_and_fire_alerts(
        db: AsyncSession,
        area: AreaOfInterest,
        analysis: Analysis,
    ):
        """Evaluate all alert conditions and create alerts if thresholds exceeded."""
        org = await db.get(Organization, area.organization_id)
        threshold_ha = area.change_threshold_ha or settings.DEFAULT_CHANGE_THRESHOLD_HA

        alerts_to_create = []

        # ── Deforestation alert ──
        if analysis.deforestation_ha and analysis.deforestation_ha >= threshold_ha:
            severity = (
                AlertSeverity.CRITICAL if analysis.deforestation_ha >= threshold_ha * 3
                else AlertSeverity.WARNING
            )
            alerts_to_create.append({
                "title":       f"Deforestation Detected — {area.name}",
                "description": (
                    f"{analysis.deforestation_ha:.1f} hectares of forest loss detected "
                    f"in {area.name}. Analysis date: {analysis.analysis_date.strftime('%Y-%m-%d')}. "
                    f"Model confidence: {(analysis.confidence_score or 0) * 100:.0f}%."
                ),
                "severity":     severity,
                "change_ha":    analysis.deforestation_ha,
                "change_type":  "deforestation",
                "affected_geojson": analysis.new_deforestation_geojson,
            })

        # ── Critical risk alert ──
        if analysis.risk_level == "critical" and (
            not area.last_alert_at or
            (datetime.utcnow() - area.last_alert_at).total_seconds() > settings.ALERT_COOLDOWN_HOURS * 3600
        ):
            alerts_to_create.append({
                "title":       f"Critical Forest Risk — {area.name}",
                "description": (
                    f"AI risk model predicts high deforestation probability in {area.name}. "
                    f"Predicted loss: {analysis.predicted_loss_30d_ha:.1f}ha in next 30 days. "
                    f"Risk score: {(analysis.risk_score or 0):.2f}/1.0"
                ),
                "severity":    AlertSeverity.CRITICAL,
                "change_ha":   analysis.predicted_loss_30d_ha,
                "change_type": "risk_forecast",
                "affected_geojson": None,
            })

        # ── NDVI decline alert ──
        if analysis.ndvi_mean and analysis.ndvi_mean < 0.35:
            alerts_to_create.append({
                "title":       f"Low Vegetation Health — {area.name}",
                "description": (
                    f"NDVI index dropped to {analysis.ndvi_mean:.3f} in {area.name}, "
                    f"indicating stressed or degraded vegetation."
                ),
                "severity":    AlertSeverity.WARNING,
                "change_ha":   analysis.degradation_ha or 0,
                "change_type": "degradation",
                "affected_geojson": None,
            })

        # Create all alerts
        for alert_data in alerts_to_create:
            alert = Alert(
                area_id=area.id,
                organization_id=area.organization_id,
                analysis_id=analysis.id,
                status=AlertStatus.ACTIVE,
                **alert_data,
            )
            db.add(alert)
            await db.flush()

            # Fire notifications
            await AlertService.send_notifications(db, alert, org)

        if alerts_to_create:
            area.last_alert_at = datetime.utcnow()

    @staticmethod
    async def _get_previous_analysis(
        db: AsyncSession,
        area_id: int,
        current_id: int,
    ) -> Optional[Analysis]:
        """Get the most recent completed analysis before the current one."""
        result = await db.execute(
            select(Analysis)
            .where(
                and_(
                    Analysis.area_id == area_id,
                    Analysis.status == AnalysisStatus.COMPLETED,
                    Analysis.id != current_id,
                )
            )
            .order_by(Analysis.analysis_date.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    @staticmethod
    async def _fetch_temporal_bands(
        geojson: dict,
        current_date: datetime,
        area_ha: float,
        num_steps: int = 6,
    ) -> list:
        """
        Fetch a time series of band arrays for temporal model input.
        Returns list of numpy arrays (C, H, W) for the past num_steps * 30 days.
        """
        # In production: fetch real GEE imagery for each time step
        # For now, generate synthetic temporal variation for demo
        band_arrays = []
        for i in range(num_steps):
            date = current_date - timedelta(days=i * 30)
            # Simulate gradual forest loss over time (in production: real imagery)
            C, H, W = 10, 256, 256
            arr = np.random.rand(C, H, W).astype(np.float32)
            # Make NDVI band (index 7) realistic — higher for forest
            arr[7] = np.clip(
                np.random.normal(0.65 - i * 0.01, 0.1, (H, W)),
                0, 1
            ).astype(np.float32)
            band_arrays.insert(0, arr)  # oldest first

        return band_arrays

    @staticmethod
    def _geometry_to_geojson(geometry) -> dict:
        """Convert PostGIS geometry to GeoJSON dict."""
        from geoalchemy2.shape import to_shape
        from shapely.geometry import mapping
        try:
            shape = to_shape(geometry)
            return mapping(shape)
        except Exception:
            # Fallback demo polygon
            return {
                "type": "Polygon",
                "coordinates": [[
                    [-60.0, -3.0], [-59.0, -3.0],
                    [-59.0, -2.0], [-60.0, -2.0], [-60.0, -3.0]
                ]]
            }
