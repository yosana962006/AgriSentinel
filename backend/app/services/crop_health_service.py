"""Field crop health synchronization, FieldMemoryRecord caching, and trend orchestration."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.database.models import Field, FieldMemoryRecord
from geospatial.satellite.sentinel2_extractor import (
    extract_sentinel2_for_item,
    search_stac_items_for_geometry,
)
from ml.crop_health.analyzer import analyze_field_crop_health


def _load_cached_satellite_records(
    db: Session,
    field_id: int,
    start_date: date,
    end_date: date,
) -> dict[str, dict[str, Any]]:
    rows = db.scalars(
        select(FieldMemoryRecord)
        .where(
            FieldMemoryRecord.field_id == field_id,
            FieldMemoryRecord.source_type == "satellite",
            FieldMemoryRecord.observation_date >= start_date,
            FieldMemoryRecord.observation_date <= end_date,
        )
        .order_by(FieldMemoryRecord.observation_date.asc())
    ).all()

    by_scene: dict[str, dict[str, Any]] = {}
    for row in rows:
        payload = json.loads(row.payload_json)
        scene_id = payload.get("scene_id")
        if scene_id:
            by_scene[scene_id] = payload
    return by_scene


def get_or_sync_field_crop_health(
    db: Session,
    field: Field,
    start_date: date,
    end_date: date,
    sync: bool = True,
    max_scenes: int = 8,
) -> dict[str, Any]:
    """Retrieve Sentinel-2 field-polygon observations, caching extracted metrics in FieldMemoryRecord."""
    cached_by_scene = _load_cached_satellite_records(db, field.id, start_date, end_date)
    extraction_errors: list[dict[str, str]] = []
    newly_extracted = 0

    if sync:
        geometry = json.loads(field.geometry_geojson)
        items = search_stac_items_for_geometry(
            geometry_geojson=geometry,
            start_date=start_date,
            end_date=end_date,
            max_cloud_cover=80.0,
            limit=max_scenes,
        )
        uncached = [item for item in items if item.id not in cached_by_scene]

        if uncached:
            def _extract(item):
                try:
                    return True, item, extract_sentinel2_for_item(item, geometry), None
                except Exception as exc:
                    return False, item, None, str(exc)

            with ThreadPoolExecutor(max_workers=4) as pool:
                results = list(pool.map(_extract, uncached))

            for ok, item, obs, err in results:
                if ok and obs is not None:
                    cached_by_scene[item.id] = obs
                    newly_extracted += 1
                    obs_date = (
                        date.fromisoformat(obs["acquisition_date"])
                        if obs.get("acquisition_date")
                        else item.datetime.date()
                    )
                    db.add(
                        FieldMemoryRecord(
                            field_id=field.id,
                            observation_date=obs_date,
                            growth_stage=None,
                            source_type="satellite",
                            data_source="Sentinel-2 L2A (Element84 Earth Search COGs)",
                            measurement_type="derived_index",
                            evidence_quality_score=obs["quality"]["evidence_quality_score"],
                            payload_json=json.dumps(obs),
                        )
                    )
                else:
                    extraction_errors.append({"scene_id": item.id, "error": err or "Unknown error"})

            if newly_extracted > 0:
                db.commit()

    observations = sorted(
        cached_by_scene.values(),
        key=lambda obs: obs.get("acquisition_date") or "",
    )
    analysis = analyze_field_crop_health(observations)
    usable = [o for o in observations if o.get("quality", {}).get("usable_for_decision")]
    latest_usable = usable[-1] if usable else None

    cdse_configured = get_settings().optional_provider_status()["copernicus_cdse"]

    return {
        "field": {
            "id": field.id,
            "name": field.name,
            "crop_type": field.crop_type,
            "season": field.season,
            "area_hectares": field.area_hectares,
        },
        "date_range": {"start_date": start_date.isoformat(), "end_date": end_date.isoformat()},
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "sync_stats": {
            "synced": sync,
            "newly_extracted_scenes": newly_extracted,
            "total_scenes_in_window": len(observations),
            "extraction_errors": extraction_errors,
        },
        "latest_usable_observation": latest_usable,
        "trend_and_anomaly": analysis,
        "observations": observations,
        "data_distinction": {
            "field_analytics_source": (
                "Sentinel-2 L2A (10m-20m) polygon-masked surface reflectance with SCL cloud/shadow masking."
            ),
            "visual_map_overlay_source": (
                "NASA GIBS MODIS Terra 8-Day NDVI (250m) is strictly a regional visual overlay and is NOT used for field-level numeric indices."
            ),
            "sar_fallback_status": (
                "Copernicus CDSE credentials configured for Sentinel-1 SAR."
                if cdse_configured
                else "Sentinel-1 SAR fallback requires optional Copernicus CDSE credentials in .env; SAR backscatter is never equated directly to optical NDVI."
            ),
        },
    }
