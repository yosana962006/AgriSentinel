"""Tests for AgriSentinel Phase 1-2 backend, security, geodesic math, and spectral indices."""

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
from geospatial.indices.spectral import (
    compute_ndmi,
    compute_ndre,
    compute_ndvi,
    compute_ndwi_mcfeeters,
    scl_valid_vegetation_mask,
)


@pytest.fixture()
def client(tmp_path, monkeypatch):
    test_db = tmp_path / "test_agrisentinel.db"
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


def test_health_and_sources(client: TestClient):
    health = client.get("/api/v1/health")
    assert health.status_code == 200
    body = health.json()
    assert body["status"] == "ok"
    assert body["database_connected"] is True

    sources = client.get("/api/v1/sources")
    assert sources.status_code == 200
    keys = {item["key"] for item in sources.json()}
    assert {"open_meteo", "nasa_power", "element84_sentinel2", "isric_soilgrids", "ndma_sachet"}.issubset(keys)


def test_auth_and_field_isolation(client: TestClient):
    reg1 = client.post(
        "/api/v1/auth/register",
        json={
            "email": "farmer1@example.com",
            "full_name": "Farmer One",
            "preferred_language": "ta",
            "password": "StrongPassword123",
        },
    )
    assert reg1.status_code == 201
    token1 = reg1.json()["access_token"]

    reg2 = client.post(
        "/api/v1/auth/register",
        json={
            "email": "farmer2@example.com",
            "full_name": "Farmer Two",
            "preferred_language": "hi",
            "password": "StrongPassword123",
        },
    )
    assert reg2.status_code == 201
    token2 = reg2.json()["access_token"]

    sample_polygon = {
        "type": "Polygon",
        "coordinates": [
            [
                [76.9525, 11.0145],
                [76.9555, 11.0145],
                [76.9555, 11.0175],
                [76.9525, 11.0175],
                [76.9525, 11.0145],
            ]
        ],
    }

    created = client.post(
        "/api/v1/fields",
        headers={"Authorization": f"Bearer {token1}"},
        json={
            "name": "South Paddy Block",
            "crop_type": "Rice",
            "season": "Kharif",
            "state": "Tamil Nadu",
            "district": "Coimbatore",
            "geometry": sample_polygon,
        },
    )
    assert created.status_code == 201
    field_data = created.json()
    assert 10.0 < field_data["area_hectares"] < 12.0

    # User 2 cannot view or delete User 1's field
    list_u2 = client.get("/api/v1/fields", headers={"Authorization": f"Bearer {token2}"})
    assert list_u2.status_code == 200
    assert list_u2.json() == []

    del_u2 = client.delete(
        f"/api/v1/fields/{field_data['id']}",
        headers={"Authorization": f"Bearer {token2}"},
    )
    assert del_u2.status_code == 404


def test_invalid_self_intersecting_polygon_rejected(client: TestClient):
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "geo@example.com",
            "full_name": "Geo Tester",
            "preferred_language": "en",
            "password": "StrongPassword123",
        },
    )
    token = reg.json()["access_token"]

    bowtie = {
        "type": "Polygon",
        "coordinates": [
            [[76.95, 11.01], [76.96, 11.02], [76.96, 11.01], [76.95, 11.02], [76.95, 11.01]]
        ],
    }
    resp = client.post(
        "/api/v1/fields",
        headers={"Authorization": f"Bearer {token}"},
        json={"name": "Invalid Bowtie", "geometry": bowtie},
    )
    assert resp.status_code == 422


def test_spectral_indices_and_cloud_masking():
    nir = np.array([0.5, 0.2, 0.0], dtype=np.float32)
    red = np.array([0.1, 0.2, 0.0], dtype=np.float32)
    green = np.array([0.15, 0.3, 0.0], dtype=np.float32)
    swir = np.array([0.2, 0.25, 0.0], dtype=np.float32)
    red_edge = np.array([0.3, 0.2, 0.0], dtype=np.float32)

    ndvi = compute_ndvi(nir, red)
    assert np.isclose(ndvi[0], (0.5 - 0.1) / 0.6)
    assert np.isclose(ndvi[1], 0.0)
    assert np.isnan(ndvi[2])

    assert np.isclose(compute_ndwi_mcfeeters(green, nir)[0], (0.15 - 0.5) / 0.65)
    assert np.isclose(compute_ndmi(nir, swir)[0], (0.5 - 0.2) / 0.7)
    assert np.isclose(compute_ndre(nir, red_edge)[0], (0.5 - 0.3) / 0.8)

    scl = np.array([4, 8, 9, 5, 3])
    mask = scl_valid_vegetation_mask(scl)
    assert mask.tolist() == [True, False, False, True, False]
