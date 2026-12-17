"""Tests for Phase 3 map geocoding, field updates, hazards filtering, soil summary, and intelligence resilience."""

from datetime import date
from pathlib import Path
import sys

from fastapi.testclient import TestClient
import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.database import session as db_session
from backend.app.main import create_app
from backend.app.services import intelligence_service
from geospatial.hazards.ndma_sachet import filter_alerts_for_location
from geospatial.soil.soilgrids import summarize_soilgrids_payload


@pytest.fixture()
def client(tmp_path, monkeypatch):
    test_db = tmp_path / "test_phase3.db"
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


def test_direct_coordinate_search_and_validation(client: TestClient):
    ok_resp = client.get("/api/v1/geo/search", params={"q": "11.0168, 76.9558"})
    assert ok_resp.status_code == 200
    body = ok_resp.json()
    assert body["source"] == "Direct Coordinate Input"
    assert len(body["results"]) == 1
    assert body["results"][0]["lat"] == pytest.approx(11.0168)
    assert body["results"][0]["lon"] == pytest.approx(76.9558)

    bad_resp = client.get("/api/v1/geo/search", params={"q": "99.0, 200.0"})
    assert bad_resp.status_code == 422


def test_field_update_recalculates_area_and_enforces_ownership(client: TestClient):
    reg1 = client.post(
        "/api/v1/auth/register",
        json={
            "email": "owner@example.com",
            "full_name": "Field Owner",
            "preferred_language": "ta",
            "password": "StrongPassword123",
        },
    )
    token1 = reg1.json()["access_token"]

    reg2 = client.post(
        "/api/v1/auth/register",
        json={
            "email": "other@example.com",
            "full_name": "Other User",
            "preferred_language": "en",
            "password": "StrongPassword123",
        },
    )
    token2 = reg2.json()["access_token"]

    small_poly = {
        "type": "Polygon",
        "coordinates": [
            [[76.95, 11.01], [76.952, 11.01], [76.952, 11.012], [76.95, 11.012], [76.95, 11.01]]
        ],
    }
    created = client.post(
        "/api/v1/fields",
        headers={"Authorization": f"Bearer {token1}"},
        json={"name": "Plot A", "crop_type": "Rice", "geometry": small_poly},
    ).json()

    larger_poly = {
        "type": "Polygon",
        "coordinates": [
            [[76.95, 11.01], [76.954, 11.01], [76.954, 11.014], [76.95, 11.014], [76.95, 11.01]]
        ],
    }
    updated = client.patch(
        f"/api/v1/fields/{created['id']}",
        headers={"Authorization": f"Bearer {token1}"},
        json={"name": "Plot A Expanded", "crop_type": "Maize", "geometry": larger_poly},
    )
    assert updated.status_code == 200
    u_body = updated.json()
    assert u_body["name"] == "Plot A Expanded"
    assert u_body["crop_type"] == "Maize"
    assert u_body["area_hectares"] > created["area_hectares"] * 3.5

    forbidden = client.patch(
        f"/api/v1/fields/{created['id']}",
        headers={"Authorization": f"Bearer {token2}"},
        json={"name": "Hijacked"},
    )
    assert forbidden.status_code == 404


def test_soilgrids_summary_and_hazard_filtering():
    raw_soil = {
        "data": {
            "properties": {
                "layers": [
                    {
                        "name": "phh2o",
                        "unit_measure": {"d_factor": 10},
                        "depths": [{"values": {"mean": 68}}, {"values": {"mean": 70}}],
                    },
                    {
                        "name": "soc",
                        "unit_measure": {"d_factor": 10},
                        "depths": [{"values": {"mean": 120}}],
                    },
                    {
                        "name": "sand",
                        "unit_measure": {"d_factor": 10},
                        "depths": [{"values": {"mean": 400}}],
                    },
                    {
                        "name": "silt",
                        "unit_measure": {"d_factor": 10},
                        "depths": [{"values": {"mean": 300}}],
                    },
                    {
                        "name": "clay",
                        "unit_measure": {"d_factor": 10},
                        "depths": [{"values": {"mean": 300}}],
                    },
                ]
            }
        }
    }
    summary = summarize_soilgrids_payload(raw_soil)
    assert summary["ph_h2o"] == 6.9
    assert summary["soil_organic_carbon_g_kg"] == 12.0
    assert summary["estimated_texture_class"] == "Clay Loam"
    assert summary["npk_live_available"] is False

    alerts = [
        {
            "identifier": "1",
            "disaster_type": "Heavy Rain",
            "area_description": "Coimbatore district of Tamil Nadu",
            "warning_message": "Heavy rainfall likely in Coimbatore",
            "centroid_lat": 11.02,
            "centroid_lon": 76.96,
        },
        {
            "identifier": "2",
            "disaster_type": "Avalanche",
            "area_description": "Kinnaur district of Himachal Pradesh",
            "warning_message": "Avalanche alert",
            "centroid_lat": 31.6,
            "centroid_lon": 78.4,
        },
    ]
    nearby = filter_alerts_for_location(
        alerts, latitude=11.0168, longitude=76.9558, state="Tamil Nadu", district="Coimbatore"
    )
    assert len(nearby) == 1
    assert nearby[0]["identifier"] == "1"


def test_intelligence_graceful_degradation_on_partial_failure(monkeypatch):
    monkeypatch.setattr(
        intelligence_service,
        "fetch_forecast",
        lambda lat, lon, days=7: {
            "data": {
                "current": {"temperature_2m": 28.5, "relative_humidity_2m": 62},
                "daily": {
                    "time": ["2026-12-17"],
                    "temperature_2m_max": [31.0],
                    "temperature_2m_min": [21.0],
                    "precipitation_sum": [2.4],
                    "precipitation_probability_max": [40],
                    "et0_fao_evapotranspiration": [4.1],
                    "wind_speed_10m_max": [12.0],
                },
            }
        },
    )
    monkeypatch.setattr(
        intelligence_service,
        "fetch_historical_climate",
        lambda lat, lon, s, e: {"data": {"daily": {"time": [], "temperature_2m_mean": [], "precipitation_sum": [], "et0_fao_evapotranspiration": []}}},
    )
    monkeypatch.setattr(
        intelligence_service,
        "fetch_agroclimatology_daily",
        lambda lat, lon, s, e: {"data": {"properties": {"parameter": {}}}},
    )

    def _boom(*args, **kwargs):
        raise RuntimeError("Simulated SoilGrids rate limit")

    monkeypatch.setattr(intelligence_service, "fetch_soil_properties", _boom)
    monkeypatch.setattr(intelligence_service, "search_sentinel2_scenes", lambda *a, **k: [])
    monkeypatch.setattr(
        intelligence_service,
        "fetch_ndma_sachet_alerts",
        lambda limit=50: {"portal_url": "https://sachet.ndma.gov.in/", "alerts": []},
    )

    report = intelligence_service.build_location_intelligence(
        latitude=11.0168,
        longitude=76.9558,
        start_date=date(2026, 11, 17),
        end_date=date(2026, 12, 17),
    )
    assert report["weather"]["available"] is True
    assert report["weather"]["seven_day_rain_mm"] == 2.4
    assert report["soil"]["available"] is False
    assert "Simulated SoilGrids rate limit" in report["soil"]["error"]
