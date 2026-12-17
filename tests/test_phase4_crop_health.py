"""Tests for Phase 4 Sentinel-2 crop health extraction, SCL masking, quality scoring, and Field Memory."""

from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import sys

from fastapi.testclient import TestClient
import numpy as np
import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.database import session as db_session
from backend.app.main import create_app
from backend.app.services import crop_health_service
from geospatial.satellite.quality import score_satellite_observation
from geospatial.satellite.sentinel2_extractor import extract_field_metrics_from_arrays
from ml.crop_health.analyzer import analyze_field_crop_health


@pytest.fixture()
def client(tmp_path, monkeypatch):
    test_db = tmp_path / "test_phase4.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{test_db.as_posix()}")

    from backend.app.core.config import get_settings

    get_settings.cache_clear()
    db_session.engine = db_session._build_engine()
    db_session.SessionLocal.configure(bind=db_session.engine)
    db_session.init_db()

    app = create_app()
    with TestClient(app) as test_client:
        yield test_client

    db_session.engine.dispose()
    get_settings.cache_clear()


def test_scl_cloud_and_shadow_masking_in_polygon_metrics():
    shape = (2, 2)
    nir = np.full(shape, 0.50, dtype=np.float64)
    red = np.full(shape, 0.10, dtype=np.float64)
    green = np.full(shape, 0.12, dtype=np.float64)
    rededge1 = np.full(shape, 0.25, dtype=np.float64)
    swir16 = np.full(shape, 0.20, dtype=np.float64)

    # Make the clouded pixel artificially high reflectance to prove SCL masking excludes it
    nir[0, 1] = 0.90
    red[0, 1] = 0.85

    # (0,0)=Vegetation(4), (0,1)=CloudHigh(9), (1,0)=CloudShadow(3), (1,1)=Vegetation(4)
    scl = np.array([[4, 9], [3, 4]], dtype=np.uint8)
    poly_mask = np.ones(shape, dtype=bool)

    obs = extract_field_metrics_from_arrays(
        green=green,
        red=red,
        rededge1=rededge1,
        nir=nir,
        swir16=swir16,
        scl=scl,
        polygon_mask=poly_mask,
        scene_id="S2A_TEST_CLEAR_MIX",
        acquisition_dt=datetime.now(timezone.utc) - timedelta(days=3),
        platform="sentinel-2a",
        tile_cloud_cover_pct=15.0,
    )

    assert obs["total_polygon_pixels"] == 4
    assert obs["valid_pixel_count"] == 2
    assert obs["cloud_shadow_pixels"] == 2
    assert obs["polygon_cloud_shadow_pct"] == 50.0
    assert obs["quality"]["valid_pixel_ratio"] == 0.5
    assert obs["indices"]["ndvi"]["mean"] == pytest.approx(0.6667, abs=1e-4)
    assert obs["indices"]["ndmi"]["mean"] == pytest.approx((0.5 - 0.2) / 0.7, abs=1e-4)
    assert obs["indices"]["ndre"]["mean"] == pytest.approx((0.5 - 0.25) / 0.75, abs=1e-4)
    assert obs["indices"]["ndwi"]["mean"] == pytest.approx((0.12 - 0.5) / 0.62, abs=1e-4)


def test_fully_clouded_polygon_yields_unusable_null_indices():
    shape = (3, 3)
    arr = np.full(shape, 0.4, dtype=np.float64)
    scl = np.full(shape, 9, dtype=np.uint8)  # All high-probability cloud
    poly_mask = np.ones(shape, dtype=bool)

    obs = extract_field_metrics_from_arrays(
        green=arr,
        red=arr,
        rededge1=arr,
        nir=arr,
        swir16=arr,
        scl=scl,
        polygon_mask=poly_mask,
        scene_id="S2B_TEST_CLOUDED",
        acquisition_dt=datetime.now(timezone.utc) - timedelta(days=2),
        platform="sentinel-2b",
        tile_cloud_cover_pct=92.0,
    )

    assert obs["valid_pixel_count"] == 0
    assert obs["quality"]["usable_for_decision"] is False
    assert obs["quality"]["confidence_tier"] == "unusable"
    assert obs["indices"]["ndvi"]["mean"] is None


def test_quality_scoring_tiers():
    now = datetime.now(timezone.utc)
    high = score_satellite_observation(now - timedelta(days=2), 5.0, 100, 100, reference_now=now)
    assert high["confidence_tier"] == "high"
    assert high["usable_for_decision"] is True

    stale_partial = score_satellite_observation(
        now - timedelta(days=50), 30.0, 40, 100, reference_now=now
    )
    assert stale_partial["evidence_quality_score"] < high["evidence_quality_score"]
    assert stale_partial["confidence_tier"] in {"low", "medium"}


def test_crop_health_analyzer_anomaly_and_clouded_cases():
    clouded_only = [
        {
            "scene_id": "S1",
            "acquisition_date": "2026-12-10",
            "quality": {"usable_for_decision": False, "confidence_tier": "unusable"},
            "indices": {"ndvi": {"mean": None}, "ndmi": {"mean": None}},
        }
    ]
    res_cloud = analyze_field_crop_health(clouded_only)
    assert res_cloud["status"] == "insufficient_clear_evidence"

    drop_series = [
        {
            "scene_id": "S1",
            "acquisition_date": "2026-11-10",
            "quality": {"usable_for_decision": True, "confidence_tier": "high"},
            "indices": {"ndvi": {"mean": 0.65}, "ndmi": {"mean": 0.20}},
        },
        {
            "scene_id": "S2",
            "acquisition_date": "2026-11-25",
            "quality": {"usable_for_decision": True, "confidence_tier": "high"},
            "indices": {"ndvi": {"mean": 0.62}, "ndmi": {"mean": 0.18}},
        },
        {
            "scene_id": "S3",
            "acquisition_date": "2026-12-10",
            "quality": {"usable_for_decision": True, "confidence_tier": "high"},
            "indices": {"ndvi": {"mean": 0.39}, "ndmi": {"mean": -0.05}},
        },
    ]
    res_drop = analyze_field_crop_health(drop_series)
    assert res_drop["status"] == "anomaly_drop"
    assert res_drop["delta_ndvi"] < -0.20
    assert any("NDMI" in rec for rec in res_drop["recommendations"])


def test_crop_health_api_caches_in_field_memory_and_isolates_users(client: TestClient, monkeypatch):
    reg1 = client.post(
        "/api/v1/auth/register",
        json={
            "email": "sat1@example.com",
            "full_name": "Sat Farmer",
            "preferred_language": "ta",
            "password": "StrongPassword123",
        },
    )
    token1 = reg1.json()["access_token"]

    reg2 = client.post(
        "/api/v1/auth/register",
        json={
            "email": "sat2@example.com",
            "full_name": "Other Farmer",
            "preferred_language": "en",
            "password": "StrongPassword123",
        },
    )
    token2 = reg2.json()["access_token"]

    field_id = client.post(
        "/api/v1/fields",
        headers={"Authorization": f"Bearer {token1}"},
        json={
            "name": "Paddy North",
            "crop_type": "Rice",
            "geometry": {
                "type": "Polygon",
                "coordinates": [
                    [[76.95, 11.01], [76.954, 11.01], [76.954, 11.014], [76.95, 11.014], [76.95, 11.01]]
                ],
            },
        },
    ).json()["id"]

    class FakeItem:
        def __init__(self, scene_id: str, dt: datetime):
            self.id = scene_id
            self.datetime = dt
            self.properties = {"eo:cloud_cover": 8.0, "platform": "sentinel-2c"}

    fake_items = [
        FakeItem("S2C_FAKE_1", datetime(2026, 11, 20, 5, 25, tzinfo=timezone.utc)),
        FakeItem("S2C_FAKE_2", datetime(2026, 12, 10, 5, 25, tzinfo=timezone.utc)),
    ]

    extract_calls = {"count": 0}

    def fake_extract(item, geometry):
        extract_calls["count"] += 1
        ndvi_val = 0.52 if item.id == "S2C_FAKE_1" else 0.61
        return {
            "scene_id": item.id,
            "acquisition_datetime": item.datetime.isoformat(),
            "acquisition_date": item.datetime.date().isoformat(),
            "platform": "sentinel-2c",
            "tile_cloud_cover_pct": 8.0,
            "total_polygon_pixels": 120,
            "valid_pixel_count": 115,
            "cloud_shadow_pixels": 5,
            "polygon_cloud_shadow_pct": 4.17,
            "quality": {
                "evidence_quality_score": 0.95,
                "confidence_tier": "high",
                "usable_for_decision": True,
                "valid_pixel_ratio": 0.9583,
                "age_days": 7,
                "reasons": ["Clear field polygon."],
            },
            "indices": {
                "ndvi": {"mean": ndvi_val, "median": ndvi_val, "std": 0.04, "min": 0.4, "max": 0.7, "p10": 0.45, "p90": 0.68},
                "ndwi": {"mean": -0.4, "median": -0.4, "std": 0.03, "min": -0.5, "max": -0.3, "p10": -0.45, "p90": -0.35},
                "ndmi": {"mean": 0.12, "median": 0.12, "std": 0.03, "min": 0.05, "max": 0.2, "p10": 0.08, "p90": 0.17},
                "ndre": {"mean": 0.34, "median": 0.34, "std": 0.03, "min": 0.25, "max": 0.42, "p10": 0.29, "p90": 0.39},
            },
            "provenance": {
                "data_source": "Sentinel-2 L2A (Element84 Earth Search COGs)",
                "spatial_resolution": "10m-20m",
                "measurement_type": "derived_index",
                "scl_mask_applied": True,
                "formulas": {},
            },
        }

    monkeypatch.setattr(
        crop_health_service, "search_stac_items_for_geometry", lambda **kwargs: fake_items
    )
    monkeypatch.setattr(crop_health_service, "extract_sentinel2_for_item", fake_extract)

    first = client.get(
        f"/api/v1/fields/{field_id}/crop-health",
        params={"start_date": "2026-11-01", "end_date": "2026-12-17", "sync": True},
        headers={"Authorization": f"Bearer {token1}"},
    )
    assert first.status_code == 200
    body1 = first.json()
    assert body1["sync_stats"]["newly_extracted_scenes"] == 2
    assert body1["trend_and_anomaly"]["status"] == "improving"
    assert extract_calls["count"] == 2

    # Second call reuses FieldMemoryRecord cache without calling extract again
    second = client.get(
        f"/api/v1/fields/{field_id}/crop-health",
        params={"start_date": "2026-11-01", "end_date": "2026-12-17", "sync": True},
        headers={"Authorization": f"Bearer {token1}"},
    )
    assert second.status_code == 200
    assert second.json()["sync_stats"]["newly_extracted_scenes"] == 0
    assert extract_calls["count"] == 2

    # Other user cannot access
    denied = client.get(
        f"/api/v1/fields/{field_id}/crop-health",
        headers={"Authorization": f"Bearer {token2}"},
    )
    assert denied.status_code == 404
