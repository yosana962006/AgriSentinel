"""Windowed Sentinel-2 L2A Cloud-Optimized GeoTIFF (COG) field polygon extractor."""

from datetime import date, datetime
from typing import Any

import numpy as np
from pyproj import Transformer
from pystac_client import Client
import rasterio
from rasterio.enums import Resampling
from rasterio.features import geometry_mask
from rasterio.warp import reproject
from rasterio.windows import Window, from_bounds
from shapely.geometry import shape
from shapely.ops import transform as shapely_transform

from geospatial.indices.spectral import (
    compute_ndmi,
    compute_ndre,
    compute_ndvi,
    compute_ndwi_mcfeeters,
    scl_valid_vegetation_mask,
)
from geospatial.satellite.quality import score_satellite_observation

EARTH_SEARCH_STAC_URL = "https://earth-search.aws.element84.com/v1"
REQUIRED_ASSETS = ("green", "red", "rededge1", "nir", "swir16", "scl")


def _asset_radiometric_params(item: Any, asset_key: str) -> tuple[float, float, float]:
    """Return (scale, offset, nodata) from STAC raster:bands metadata with safe Sentinel-2 defaults."""
    asset = item.assets[asset_key]
    raster_bands = asset.extra_fields.get("raster:bands") or []
    if raster_bands:
        meta = raster_bands[0]
        scale = float(meta.get("scale", 0.0001))
        offset = float(meta.get("offset", 0.0))
        nodata = float(meta.get("nodata", 0.0))
        return scale, offset, nodata

    baseline = str(item.properties.get("s2:processing_baseline") or "")
    boa_applied = bool(item.properties.get("earthsearch:boa_offset_applied", False))
    offset = -0.1 if (boa_applied or baseline >= "04.00") else 0.0
    return 0.0001, offset, 0.0


def _read_polygon_window_10m(
    href: str,
    poly_utm: Any,
) -> tuple[np.ndarray, rasterio.Affine, rasterio.CRS, tuple[int, int], float | None]:
    """Read a tightly bounded 10 m raster window around poly_utm."""
    with rasterio.open(href) as src:
        minx, miny, maxx, maxy = poly_utm.bounds
        raw_win = from_bounds(minx, miny, maxx, maxy, transform=src.transform)
        col_off = max(0, int(np.floor(raw_win.col_off)) - 1)
        row_off = max(0, int(np.floor(raw_win.row_off)) - 1)
        col_end = min(src.width, int(np.ceil(raw_win.col_off + raw_win.width)) + 1)
        row_end = min(src.height, int(np.ceil(raw_win.row_off + raw_win.height)) + 1)
        win = Window(col_off, row_off, max(1, col_end - col_off), max(1, row_end - row_off))
        data = src.read(1, window=win)
        win_transform = src.window_transform(win)
        return data, win_transform, src.crs, data.shape, src.nodata


def _reproject_asset_to_target(
    href: str,
    poly_utm: Any,
    target_shape: tuple[int, int],
    target_transform: rasterio.Affine,
    target_crs: rasterio.CRS,
    resampling: Resampling,
    dtype: np.dtype,
) -> np.ndarray:
    """Read a 20 m asset window and resample onto the exact 10 m field target grid."""
    with rasterio.open(href) as src:
        minx, miny, maxx, maxy = poly_utm.bounds
        raw_win = from_bounds(minx, miny, maxx, maxy, transform=src.transform)
        col_off = max(0, int(np.floor(raw_win.col_off)) - 2)
        row_off = max(0, int(np.floor(raw_win.row_off)) - 2)
        col_end = min(src.width, int(np.ceil(raw_win.col_off + raw_win.width)) + 2)
        row_end = min(src.height, int(np.ceil(raw_win.row_off + raw_win.height)) + 2)
        win = Window(col_off, row_off, max(1, col_end - col_off), max(1, row_end - row_off))
        src_arr = src.read(1, window=win)
        src_transform = src.window_transform(win)

        dst = np.zeros(target_shape, dtype=dtype)
        reproject(
            source=src_arr,
            destination=dst,
            src_transform=src_transform,
            src_crs=src.crs,
            dst_transform=target_transform,
            dst_crs=target_crs,
            resampling=resampling,
        )
        return dst


def _scale_reflectance(dn: np.ndarray, scale: float, offset: float, nodata: float) -> np.ndarray:
    arr = dn.astype(np.float64)
    invalid = ~np.isfinite(arr) | (arr == nodata)
    reflectance = arr * scale + offset
    reflectance = np.clip(reflectance, 0.0, 1.0)
    reflectance[invalid] = np.nan
    return reflectance


def summarize_index_values(values: np.ndarray, valid_mask: np.ndarray) -> dict[str, float | None]:
    """Summarize valid field-polygon pixels into mean, median, std, min, max, p10, p90."""
    pts = values[valid_mask & np.isfinite(values)]
    if pts.size == 0:
        return {
            "mean": None,
            "median": None,
            "std": None,
            "min": None,
            "max": None,
            "p10": None,
            "p90": None,
        }
    return {
        "mean": round(float(np.mean(pts)), 4),
        "median": round(float(np.median(pts)), 4),
        "std": round(float(np.std(pts)), 4),
        "min": round(float(np.min(pts)), 4),
        "max": round(float(np.max(pts)), 4),
        "p10": round(float(np.percentile(pts, 10)), 4),
        "p90": round(float(np.percentile(pts, 90)), 4),
    }


def extract_field_metrics_from_arrays(
    green: np.ndarray,
    red: np.ndarray,
    rededge1: np.ndarray,
    nir: np.ndarray,
    swir16: np.ndarray,
    scl: np.ndarray,
    polygon_mask: np.ndarray,
    scene_id: str,
    acquisition_dt: datetime | None,
    platform: str | None,
    tile_cloud_cover_pct: float | None,
) -> dict[str, Any]:
    """Pure array-level extraction for deterministic unit testing and COG pipeline reuse."""
    total_pixels = int(np.sum(polygon_mask))
    clear_scl_mask = scl_valid_vegetation_mask(scl)
    finite_bands = (
        np.isfinite(green)
        & np.isfinite(red)
        & np.isfinite(rededge1)
        & np.isfinite(nir)
        & np.isfinite(swir16)
    )
    valid_mask = polygon_mask & clear_scl_mask & finite_bands
    valid_pixels = int(np.sum(valid_mask))

    cloud_shadow_mask = polygon_mask & np.isin(scl, [2, 3, 8, 9, 10])
    cloud_shadow_pixels = int(np.sum(cloud_shadow_mask))
    polygon_cloud_shadow_pct = (
        round((cloud_shadow_pixels / total_pixels) * 100.0, 2) if total_pixels > 0 else 100.0
    )

    ndvi_arr = compute_ndvi(nir, red)
    ndwi_arr = compute_ndwi_mcfeeters(green, nir)
    ndmi_arr = compute_ndmi(nir, swir16)
    ndre_arr = compute_ndre(nir, rededge1)

    quality = score_satellite_observation(
        acquisition_dt=acquisition_dt,
        tile_cloud_cover_pct=tile_cloud_cover_pct,
        valid_pixel_count=valid_pixels,
        total_polygon_pixels=total_pixels,
    )

    return {
        "scene_id": scene_id,
        "acquisition_datetime": acquisition_dt.isoformat() if acquisition_dt else None,
        "acquisition_date": acquisition_dt.date().isoformat() if acquisition_dt else None,
        "platform": platform or "sentinel-2",
        "tile_cloud_cover_pct": (
            round(float(tile_cloud_cover_pct), 2) if tile_cloud_cover_pct is not None else None
        ),
        "total_polygon_pixels": total_pixels,
        "valid_pixel_count": valid_pixels,
        "cloud_shadow_pixels": cloud_shadow_pixels,
        "polygon_cloud_shadow_pct": polygon_cloud_shadow_pct,
        "quality": quality,
        "indices": {
            "ndvi": summarize_index_values(ndvi_arr, valid_mask),
            "ndwi": summarize_index_values(ndwi_arr, valid_mask),
            "ndmi": summarize_index_values(ndmi_arr, valid_mask),
            "ndre": summarize_index_values(ndre_arr, valid_mask),
        },
        "provenance": {
            "data_source": "Sentinel-2 L2A (Element84 Earth Search COGs)",
            "spatial_resolution": "10m (B03/B04/B08), 20m resampled (B05/B11/SCL)",
            "measurement_type": "derived_index",
            "scl_mask_applied": True,
            "formulas": {
                "ndvi": "(B08 - B04) / (B08 + B04)",
                "ndwi": "(B03 - B08) / (B03 + B08) [McFeeters]",
                "ndmi": "(B08 - B11) / (B08 + B11)",
                "ndre": "(B08 - B05) / (B08 + B05)",
            },
        },
    }


def extract_sentinel2_for_item(item: Any, geometry_geojson: dict[str, Any]) -> dict[str, Any]:
    """Perform windowed Sentinel-2 COG extraction clipped to a GeoJSON field polygon."""
    missing = [b for b in REQUIRED_ASSETS if b not in item.assets]
    if missing:
        raise ValueError(f"Scene {item.id} missing required assets: {missing}")

    geom_wgs84 = shape(geometry_geojson)
    with rasterio.open(item.assets["nir"].href) as nir_probe:
        target_crs = nir_probe.crs

    transformer = Transformer.from_crs("EPSG:4326", target_crs, always_xy=True)
    poly_utm = shapely_transform(transformer.transform, geom_wgs84)

    nir_dn, win_transform, crs, shape_10m, _ = _read_polygon_window_10m(
        item.assets["nir"].href, poly_utm
    )
    red_dn, _, _, _, _ = _read_polygon_window_10m(item.assets["red"].href, poly_utm)
    green_dn, _, _, _, _ = _read_polygon_window_10m(item.assets["green"].href, poly_utm)

    rededge1_dn = _reproject_asset_to_target(
        item.assets["rededge1"].href,
        poly_utm,
        shape_10m,
        win_transform,
        crs,
        Resampling.bilinear,
        np.uint16,
    )
    swir16_dn = _reproject_asset_to_target(
        item.assets["swir16"].href,
        poly_utm,
        shape_10m,
        win_transform,
        crs,
        Resampling.bilinear,
        np.uint16,
    )
    scl_arr = _reproject_asset_to_target(
        item.assets["scl"].href,
        poly_utm,
        shape_10m,
        win_transform,
        crs,
        Resampling.nearest,
        np.uint8,
    )

    # Resampling may differ by shape if 10m bands matched; align defensively
    if red_dn.shape != shape_10m or green_dn.shape != shape_10m:
        raise ValueError(f"Band grid mismatch for {item.id}: {shape_10m} vs {red_dn.shape}")

    nir = _scale_reflectance(nir_dn, *_asset_radiometric_params(item, "nir"))
    red = _scale_reflectance(red_dn, *_asset_radiometric_params(item, "red"))
    green = _scale_reflectance(green_dn, *_asset_radiometric_params(item, "green"))
    rededge1 = _scale_reflectance(rededge1_dn, *_asset_radiometric_params(item, "rededge1"))
    swir16 = _scale_reflectance(swir16_dn, *_asset_radiometric_params(item, "swir16"))

    poly_mask = geometry_mask(
        [poly_utm],
        out_shape=shape_10m,
        transform=win_transform,
        invert=True,
        all_touched=True,
    )

    return extract_field_metrics_from_arrays(
        green=green,
        red=red,
        rededge1=rededge1,
        nir=nir,
        swir16=swir16,
        scl=scl_arr,
        polygon_mask=poly_mask,
        scene_id=item.id,
        acquisition_dt=item.datetime,
        platform=item.properties.get("platform"),
        tile_cloud_cover_pct=item.properties.get("eo:cloud_cover"),
    )


def search_stac_items_for_geometry(
    geometry_geojson: dict[str, Any],
    start_date: date,
    end_date: date,
    max_cloud_cover: float = 80.0,
    limit: int = 12,
) -> list[Any]:
    """Query Element84 Earth Search STAC and deduplicate to the clearest tile per acquisition date."""
    geom = shape(geometry_geojson)
    minx, miny, maxx, maxy = geom.bounds
    catalog = Client.open(EARTH_SEARCH_STAC_URL)
    search = catalog.search(
        collections=["sentinel-2-l2a"],
        bbox=[minx, miny, maxx, maxy],
        datetime=f"{start_date.isoformat()}T00:00:00Z/{end_date.isoformat()}T23:59:59Z",
        query={"eo:cloud_cover": {"lt": max_cloud_cover}},
        max_items=limit * 2,
    )

    by_date: dict[str, Any] = {}
    for item in search.items():
        if not item.datetime:
            continue
        day = item.datetime.date().isoformat()
        cloud = float(item.properties.get("eo:cloud_cover") or 100.0)
        if day not in by_date or cloud < float(by_date[day].properties.get("eo:cloud_cover") or 100.0):
            by_date[day] = item

    ordered = sorted(by_date.values(), key=lambda it: it.datetime, reverse=True)
    return ordered[:limit]
