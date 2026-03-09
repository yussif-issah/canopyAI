"""
CanopyAI — Geospatial Utilities
Helper functions for geometry, area calculation, and coordinate operations
"""
from typing import Tuple, Optional
from shapely.geometry import shape, mapping
from shapely.ops import transform
import pyproj
from functools import partial


def geojson_to_wkt(geojson: dict) -> str:
    """Convert GeoJSON geometry to WKT string."""
    return shape(geojson).wkt


def wkt_to_geojson(wkt: str) -> dict:
    """Convert WKT string to GeoJSON dict."""
    from shapely import wkt as shapely_wkt
    return mapping(shapely_wkt.loads(wkt))


def compute_area_ha(geojson: dict) -> float:
    """
    Compute area of a GeoJSON polygon in hectares.
    Projects to equal-area CRS for accuracy.
    """
    s    = shape(geojson)
    proj = pyproj.Transformer.from_crs("EPSG:4326", "EPSG:6933", always_xy=True)
    projected = transform(proj.transform, s)
    return projected.area / 10_000  # m² → ha


def get_centroid(geojson: dict) -> Tuple[float, float]:
    """Return (lat, lon) centroid of a GeoJSON geometry."""
    s = shape(geojson)
    c = s.centroid
    return round(c.y, 6), round(c.x, 6)


def get_bounding_box(geojson: dict) -> dict:
    """Return bounding box {minLon, minLat, maxLon, maxLat}."""
    s    = shape(geojson)
    minx, miny, maxx, maxy = s.bounds
    return {"minLon": minx, "minLat": miny, "maxLon": maxx, "maxLat": maxy}


def validate_polygon(geojson: dict) -> Tuple[bool, Optional[str]]:
    """
    Validate a GeoJSON polygon for use in monitoring.
    Returns (is_valid, error_message).
    """
    if not isinstance(geojson, dict):
        return False, "Geometry must be a JSON object"
    if geojson.get("type") != "Polygon":
        return False, "Geometry must be of type 'Polygon'"
    if "coordinates" not in geojson:
        return False, "Missing coordinates"
    try:
        s = shape(geojson)
    except Exception as e:
        return False, f"Invalid geometry: {e}"
    if not s.is_valid:
        return False, f"Invalid polygon topology: {s.is_valid_reason}"
    area_ha = compute_area_ha(geojson)
    if area_ha < 0.01:
        return False, "Area too small (minimum 0.01 ha / 100 m²)"
    if area_ha > 50_000_000:
        return False, "Area too large (maximum 50,000,000 ha)"
    return True, None


def simplify_geometry(geojson: dict, tolerance_m: float = 30.0) -> dict:
    """
    Simplify polygon geometry to reduce vertex count.
    tolerance_m: simplification tolerance in meters
    """
    s = shape(geojson)
    # Convert tolerance from meters to degrees (approx)
    tolerance_deg = tolerance_m / 111_320
    simplified = s.simplify(tolerance_deg, preserve_topology=True)
    return mapping(simplified)


def buffer_geometry(geojson: dict, buffer_m: float) -> dict:
    """Buffer a geometry outward by buffer_m metres."""
    proj    = pyproj.Transformer.from_crs("EPSG:4326", "EPSG:6933", always_xy=True)
    unproj  = pyproj.Transformer.from_crs("EPSG:6933", "EPSG:4326", always_xy=True)
    s       = shape(geojson)
    proj_s  = transform(proj.transform, s)
    buffered = proj_s.buffer(buffer_m)
    return mapping(transform(unproj.transform, buffered))


def tile_geometry_to_patches(geojson: dict, patch_size_m: float = 2560) -> list:
    """
    Divide a large geometry into processing patches.
    Used for large areas that exceed GEE export limits.
    Returns list of GeoJSON patches.
    """
    proj   = pyproj.Transformer.from_crs("EPSG:4326", "EPSG:6933", always_xy=True)
    unproj = pyproj.Transformer.from_crs("EPSG:6933", "EPSG:4326", always_xy=True)
    s      = shape(geojson)
    proj_s = transform(proj.transform, s)
    minx, miny, maxx, maxy = proj_s.bounds

    patches = []
    x = minx
    while x < maxx:
        y = miny
        while y < maxy:
            from shapely.geometry import box
            patch = box(x, y, min(x + patch_size_m, maxx), min(y + patch_size_m, maxy))
            clipped = proj_s.intersection(patch)
            if not clipped.is_empty and clipped.area > 0:
                patches.append(mapping(transform(unproj.transform, clipped)))
            y += patch_size_m
        x += patch_size_m
    return patches


def country_from_geometry(geojson: dict) -> Optional[str]:
    """
    Best-effort country detection from polygon centroid.
    Uses a lightweight reverse-geocoding approach.
    In production: use a proper reverse geocoding API.
    """
    try:
        lat, lon = get_centroid(geojson)
        # Simple bounding-box lookup for common countries
        # In production: use GeoPy or a PostGIS query against country polygons
        regions = [
            ("Brazil",     (-33.7, -73.9, 5.3, -34.7)),
            ("Indonesia",  (-11.0, 95.0, 6.0, 141.0)),
            ("Congo, DRC", (-13.4, 12.2, 5.3, 31.3)),
            ("Colombia",   (-4.2, -79.0, 12.5, -66.8)),
            ("Peru",       (-18.4, -81.3, -0.0, -68.6)),
            ("Ghana",      (4.7, -3.2, 11.1, 1.2)),
            ("Kenya",      (-4.7, 34.0, 4.6, 41.9)),
        ]
        for country, (minlat, minlon, maxlat, maxlon) in regions:
            if minlat <= lat <= maxlat and minlon <= lon <= maxlon:
                return country
        return None
    except Exception:
        return None
