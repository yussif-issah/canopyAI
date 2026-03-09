"""
CanopyAI — Sentinel-2 Data Download Pipeline
Downloads and preprocesses Sentinel-2 imagery for training data preparation.

Usage:
    python -m ml.pipelines.download_data \
        --geojson path/to/area.geojson \
        --start_date 2022-01-01 \
        --end_date   2024-01-01 \
        --output_dir ./ml/data/samples
"""
import argparse
import json
import os
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional, List
import numpy as np
from loguru import logger


def initialize_gee(service_account: Optional[str] = None, key_file: Optional[str] = None):
    """Initialize Google Earth Engine."""
    import ee
    try:
        if service_account and key_file:
            creds = ee.ServiceAccountCredentials(email=service_account, key_file=key_file)
            ee.Initialize(creds)
        else:
            ee.Initialize()
        logger.info("GEE initialized")
        return True
    except Exception as e:
        logger.error(f"GEE init failed: {e}")
        return False


def download_time_series(
    geojson_path: str,
    start_date: str,
    end_date: str,
    output_dir: str,
    num_timesteps: int = 6,
    patch_size: int = 256,
    cloud_threshold: float = 0.3,
):
    """
    Download a time series of Sentinel-2 patches for a given area.
    Saves as .npy files ready for training.
    """
    import ee

    with open(geojson_path) as f:
        geojson = json.load(f)

    # Handle FeatureCollection
    if geojson.get("type") == "FeatureCollection":
        geometry_json = geojson["features"][0]["geometry"]
    elif geojson.get("type") == "Feature":
        geometry_json = geojson["geometry"]
    else:
        geometry_json = geojson

    geometry = ee.Geometry.Polygon(geometry_json["coordinates"][0])

    # Generate evenly-spaced time steps
    start = datetime.strptime(start_date, "%Y-%m-%d")
    end   = datetime.strptime(end_date,   "%Y-%m-%d")
    delta = (end - start) / num_timesteps

    dates = [(start + delta * i).strftime("%Y-%m-%d") for i in range(num_timesteps)]
    logger.info(f"Downloading {num_timesteps} time steps: {dates[0]} → {dates[-1]}")

    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    sample_dir = output_path / f"sample_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    sample_dir.mkdir()

    bands_list = ["B2", "B3", "B4", "B5", "B6", "B7", "B8", "B8A", "B11", "B12"]

    def mask_clouds(image):
        scl = image.select("SCL")
        clear = scl.neq(2).And(scl.neq(3)).And(scl.neq(8)).And(scl.neq(9)).And(scl.neq(10))
        return image.updateMask(clear).divide(10000)

    for t, date_str in enumerate(dates):
        next_date = (datetime.strptime(date_str, "%Y-%m-%d") + timedelta(days=30)).strftime("%Y-%m-%d")
        logger.info(f"  Downloading t{t}: {date_str} → {next_date}")

        collection = (
            ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
            .filterBounds(geometry)
            .filterDate(date_str, next_date)
            .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", cloud_threshold * 100))
            .map(mask_clouds)
            .select(bands_list + ["SCL"])
            .sort("system:time_start")
            .first()
        )

        try:
            # Sample the image as an array
            sample = collection.select(bands_list).sampleRectangle(
                region=geometry,
                defaultValue=0,
            ).getInfo()

            # Convert to numpy array (C, H, W)
            arr = np.stack([
                np.array(sample["properties"][b], dtype=np.float32)
                for b in bands_list
            ])

            # Resize to patch_size
            import cv2
            arr_resized = np.stack([
                cv2.resize(arr[c], (patch_size, patch_size), interpolation=cv2.INTER_LINEAR)
                for c in range(arr.shape[0])
            ])

            out_path = sample_dir / f"t{t}.npy"
            np.save(out_path, arr_resized)
            logger.info(f"    Saved t{t}: shape={arr_resized.shape}")

        except Exception as e:
            logger.warning(f"    Failed for t{t}: {e}. Saving zeros.")
            arr_zeros = np.zeros((len(bands_list), patch_size, patch_size), dtype=np.float32)
            np.save(sample_dir / f"t{t}.npy", arr_zeros)

    # Generate label from Global Forest Change
    logger.info("  Downloading forest cover label...")
    try:
        gfc   = ee.Image("UMD/hansen/global_forest_change_2023_v1_11")
        cover = gfc.select("treecover2000")  # 0-100% canopy cover
        loss  = gfc.select("loss")
        gain  = gfc.select("gain")

        # Label: 0=forest (>30% cover, no loss), 1=degraded (10-30%), 2=non-forest
        label_img = cover.gt(30).And(loss.eq(0))  # dense forest, no loss
        deg_img   = cover.gt(10).And(cover.lte(30)).And(loss.eq(0))  # degraded

        label_sample = label_img.multiply(0).where(label_img, 0).where(deg_img, 1).sampleRectangle(
            region=geometry, defaultValue=2
        ).getInfo()

        label_arr = np.array(label_sample["properties"]["treecover2000"], dtype=np.int64)
        label_resized = cv2.resize(
            label_arr.astype(np.float32),
            (patch_size, patch_size),
            interpolation=cv2.INTER_NEAREST,
        ).astype(np.int64)

        np.save(sample_dir / "label.npy", label_resized)
        logger.info(f"    Label saved: shape={label_resized.shape}")

    except Exception as e:
        logger.warning(f"  Label download failed: {e}. Generating synthetic label.")
        label = np.zeros((patch_size, patch_size), dtype=np.int64)
        np.save(sample_dir / "label.npy", label)

    # Save metadata
    meta = {
        "geojson_path":  geojson_path,
        "start_date":    start_date,
        "end_date":      end_date,
        "num_timesteps": num_timesteps,
        "dates":         dates,
        "patch_size":    patch_size,
        "bands":         bands_list,
        "downloaded_at": datetime.now().isoformat(),
    }
    with open(sample_dir / "meta.json", "w") as f:
        json.dump(meta, f, indent=2)

    logger.info(f"Sample saved to {sample_dir}")
    return sample_dir


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Download Sentinel-2 training data")
    p.add_argument("--geojson",      required=True, help="Path to area GeoJSON file")
    p.add_argument("--start_date",   required=True, help="Start date YYYY-MM-DD")
    p.add_argument("--end_date",     required=True, help="End date YYYY-MM-DD")
    p.add_argument("--output_dir",   default="./ml/data/samples")
    p.add_argument("--num_timesteps", type=int, default=6)
    p.add_argument("--patch_size",   type=int, default=256)
    p.add_argument("--service_account", default=os.environ.get("GEE_SERVICE_ACCOUNT", ""))
    p.add_argument("--key_file",     default=os.environ.get("GEE_PRIVATE_KEY_PATH", ""))
    args = p.parse_args()

    if initialize_gee(args.service_account or None, args.key_file or None):
        download_time_series(
            geojson_path=args.geojson,
            start_date=args.start_date,
            end_date=args.end_date,
            output_dir=args.output_dir,
            num_timesteps=args.num_timesteps,
            patch_size=args.patch_size,
        )
