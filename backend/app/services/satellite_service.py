"""
CanopyAI — Satellite Service
Handles Google Earth Engine integration and Sentinel-2 data pipeline
"""
import asyncio
import os
import ee
import numpy as np
from datetime import datetime, timedelta
from typing import Optional, Dict, List, Tuple
from loguru import logger
from tenacity import retry, stop_after_attempt, wait_exponential
import os
from core.config import settings

base_dir = os.path.dirname(os.path.abspath(__file__))
json_path = os.path.join(base_dir, "credentials.json")

class SatelliteService:
    """
    Manages all satellite data acquisition and preprocessing
    using Google Earth Engine and Sentinel-2 imagery.
    """

    _initialized = False

    @classmethod
    async def initialize_gee(cls):
        """Initialize Google Earth Engine authentication."""
        if cls._initialized:
            return
        try:
            if settings.GEE_SERVICE_ACCOUNT and settings.GEE_PRIVATE_KEY_PATH:
                credentials = ee.ServiceAccountCredentials(
                    email=settings.GEE_SERVICE_ACCOUNT,
                    key_file= json_path,#settings.GEE_PRIVATE_KEY_PATH,
                )
                ee.Initialize(credentials, project=settings.GEE_PROJECT_ID)
            else:
                # Fallback: use default credentials (for local dev with gcloud auth)
                ee.Initialize(project=settings.GEE_PROJECT_ID)

            cls._initialized = True
            logger.info("Google Earth Engine initialized successfully")
        except Exception as e:
            logger.error(f"GEE initialization failed: {e}")
            logger.warning("Running in demo mode — using synthetic data")
            cls._initialized = False

    @staticmethod
    def geometry_to_ee(geojson_polygon: dict) -> ee.Geometry:
        """Convert GeoJSON polygon to EE Geometry."""
        coords = geojson_polygon["coordinates"][0]
        return ee.Geometry.Polygon(coords)

    @staticmethod
    def get_sentinel2_collection(
        geometry: ee.Geometry,
        start_date: str,
        end_date: str,
        cloud_threshold: float = 0.3,
    ) -> ee.ImageCollection:
        """
        Fetch Sentinel-2 Surface Reflectance collection for area and date range.
        Applies cloud masking using the SCL band.
        """
        def mask_clouds(image):
            scl = image.select("SCL")
            # SCL classes: 4=vegetation, 5=not-vegetation, 6=water
            # Exclude: 2=dark shadows, 3=cloud shadows, 8=cloud medium, 9=cloud high, 10=thin cirrus
            clear_mask = scl.neq(2).And(scl.neq(3)).And(scl.neq(8)).And(scl.neq(9)).And(scl.neq(10))
            return image.updateMask(clear_mask).divide(10000)  # Scale to 0-1

        return (
            ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
            .filterBounds(geometry)
            .filterDate(start_date, end_date)
            .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", cloud_threshold * 100))
            .map(mask_clouds)
            .select(["B2", "B3", "B4", "B5", "B6", "B7", "B8", "B8A", "B11", "B12", "SCL"])
        )

    @staticmethod
    def compute_vegetation_indices(image: ee.Image) -> ee.Image:
        """
        Compute NDVI, EVI, NBR vegetation indices from Sentinel-2 bands.
        These are the core inputs to the GAT model.
        """
        # NDVI: (NIR - Red) / (NIR + Red)
        ndvi = image.normalizedDifference(["B8", "B4"]).rename("NDVI")

        # EVI: Enhanced Vegetation Index — less saturated in dense forest
        evi = image.expression(
            "2.5 * ((NIR - RED) / (NIR + 6 * RED - 7.5 * BLUE + 1))",
            {"NIR": image.select("B8"), "RED": image.select("B4"), "BLUE": image.select("B2")},
        ).rename("EVI")

        # NBR: Normalized Burn Ratio — detects fire scars
        nbr = image.normalizedDifference(["B8A", "B12"]).rename("NBR")

        # NDWI: Water index — helps separate water from vegetation
        ndwi = image.normalizedDifference(["B3", "B8"]).rename("NDWI")

        return image.addBands([ndvi, evi, nbr, ndwi])

    @classmethod
    async def get_latest_imagery(
        cls,
        geojson_polygon: dict,
        date: Optional[datetime] = None,
        lookback_days: int = 30,
    ) -> Optional[Dict]:
        """
        Get the most recent cloud-free Sentinel-2 image for an area.
        Returns image statistics and GCS URLs.
        """
        if not cls._initialized:
            return cls._generate_demo_data(geojson_polygon, date)

        try:
            target_date = date or datetime.utcnow()
            start_date  = (target_date - timedelta(days=lookback_days)).strftime("%Y-%m-%d")
            end_date    = target_date.strftime("%Y-%m-%d")

            geometry   = cls.geometry_to_ee(geojson_polygon)
            collection = cls.get_sentinel2_collection(geometry, start_date, end_date)
            collection = collection.map(cls.compute_vegetation_indices)

            # Get the most recent image
            image      = collection.sort("system:time_start", False).first()
            image_date = ee.Date(image.get("system:time_start"))

            # Compute statistics over the area of interest
            stats = image.select(["NDVI", "EVI", "NBR", "NDWI"]).reduceRegion(
                reducer=ee.Reducer.mean().combine(ee.Reducer.min(), sharedInputs=True),
                geometry=geometry,
                scale=10,
                maxPixels=1e9,
            ).getInfo()

            cloud_cover = image.get("CLOUDY_PIXEL_PERCENTAGE").getInfo()
            image_id    = image.get("system:index").getInfo()
            acq_date    = datetime.fromtimestamp(
                image.get("system:time_start").getInfo() / 1000
            )

            return {
                "image_id":       image_id,
                "acquisition_date": acq_date,
                "cloud_cover_pct": cloud_cover / 100,
                "ndvi_mean":      stats.get("NDVI_mean"),
                "ndvi_min":       stats.get("NDVI_min"),
                "evi_mean":       stats.get("EVI_mean"),
                "nbr_mean":       stats.get("NBR_mean"),
                "ndwi_mean":      stats.get("NDWI_mean"),
                "image_object":   image,
                "geometry":       geometry,
            }

        except Exception as e:
            logger.error(f"Failed to get satellite imagery: {e}")
            return cls._generate_demo_data(geojson_polygon, date)

    @classmethod
    async def compute_change_detection(
        cls,
        geojson_polygon: dict,
        baseline_image: Optional[ee.Image],
        current_image: ee.Image,
        geometry: ee.Geometry,
    ) -> Dict:
        """
        Compute change between two satellite images.
        Returns forest change statistics and GeoJSON of changed areas.
        """
        if not cls._initialized:
            return cls._generate_demo_change_data()

        try:
            # Compute NDVI difference
            ndvi_before = baseline_image.select("NDVI") if baseline_image else None
            ndvi_after  = current_image.select("NDVI")

            if ndvi_before:
                ndvi_change = ndvi_after.subtract(ndvi_before).rename("NDVI_change")
            else:
                ndvi_change = ee.Image.constant(0).rename("NDVI_change")

            # Threshold: NDVI drop > 0.2 = likely forest loss
            deforestation_mask = ndvi_change.lt(-0.2).And(ndvi_after.lt(0.3))
            degradation_mask   = ndvi_change.lt(-0.1).And(ndvi_change.gte(-0.2))

            # Compute areas in hectares (10m pixel = 0.01 ha)
            pixel_area = ee.Image.pixelArea().divide(10000)  # m² to ha

            def compute_area(mask):
                return (
                    mask.multiply(pixel_area)
                    .reduceRegion(
                        reducer=ee.Reducer.sum(),
                        geometry=geometry,
                        scale=10,
                        maxPixels=1e9,
                    )
                    .values()
                    .get(0)
                    .getInfo()
                ) or 0.0

            deforestation_ha = compute_area(deforestation_mask)
            degradation_ha   = compute_area(degradation_mask)

            # Get GeoJSON of deforested areas for alert visualization
            deforested_vectors = None
            if deforestation_ha > 0.1:
                try:
                    vectors = deforestation_mask.reduceToVectors(
                        geometry=geometry,
                        scale=30,
                        geometryType="polygon",
                        maxPixels=1e6,
                    )
                    deforested_vectors = vectors.getInfo()
                except Exception:
                    pass  # Non-critical — alert still fires without polygon

            # NDVI change stats
            change_stats = ndvi_change.reduceRegion(
                reducer=ee.Reducer.mean(),
                geometry=geometry,
                scale=10,
                maxPixels=1e9,
            ).getInfo()

            return {
                "deforestation_ha":    round(deforestation_ha, 3),
                "degradation_ha":      round(degradation_ha, 3),
                "ndvi_change_mean":    change_stats.get("NDVI_change", 0),
                "deforested_geojson":  deforested_vectors,
            }

        except Exception as e:
            logger.error(f"Change detection failed: {e}")
            return cls._generate_demo_change_data()

    @classmethod
    async def export_image_to_gcs(
        cls,
        image: ee.Image,
        geometry: ee.Geometry,
        filename: str,
        folder: str = "canopyai-imagery",
    ) -> Optional[str]:
        """Export a GEE image to Google Cloud Storage."""
        if not cls._initialized:
            return None
        try:
            task = ee.batch.Export.image.toCloudStorage(
                image=image.visualize(
                    bands=["B4", "B3", "B2"],
                    min=0, max=0.3, gamma=1.4,
                ),
                description=filename,
                bucket=settings.GCS_BUCKET_NAME,
                fileNamePrefix=f"{folder}/{filename}",
                region=geometry,
                scale=10,
                maxPixels=1e9,
            )
            task.start()
            logger.info(f"GEE export task started: {filename}")
            return f"gs://{settings.GCS_BUCKET_NAME}/{folder}/{filename}.tif"
        except Exception as e:
            logger.error(f"GEE export failed: {e}")
            return None

    @staticmethod
    def _generate_demo_data(geojson_polygon: dict, date: Optional[datetime] = None) -> Dict:
        """Generate realistic demo data when GEE is not available."""
        import random
        random.seed(str(geojson_polygon)[:20])
        return {
            "image_id":        f"DEMO_S2_{datetime.utcnow().strftime('%Y%m%d')}",
            "acquisition_date": date or datetime.utcnow(),
            "cloud_cover_pct": round(random.uniform(0.02, 0.15), 3),
            "ndvi_mean":       round(random.uniform(0.55, 0.82), 4),
            "ndvi_min":        round(random.uniform(0.20, 0.45), 4),
            "evi_mean":        round(random.uniform(0.40, 0.70), 4),
            "nbr_mean":        round(random.uniform(0.45, 0.75), 4),
            "ndwi_mean":       round(random.uniform(-0.30, -0.10), 4),
            "image_object":    None,
            "geometry":        None,
        }

    @staticmethod
    def _generate_demo_change_data() -> Dict:
        """Generate realistic demo change data."""
        import random
        deforestation = round(random.uniform(0.5, 15.0), 2)
        return {
            "deforestation_ha":   deforestation,
            "degradation_ha":     round(random.uniform(0.2, 5.0), 2),
            "ndvi_change_mean":   round(-deforestation / 100, 4),
            "deforested_geojson": None,
        }
