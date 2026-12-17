"""Phase 2 live API and dataset verification script for AgriSentinel.

Verifies keyless public sources over a representative agricultural test coordinate
(Coimbatore, Tamil Nadu: 11.0168, 76.9558) and writes a structured verification
report to data/metadata/api_verification_report.json without fabricating data.
"""

from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import httpx

from geospatial.hazards.ndma_sachet import fetch_ndma_sachet_alerts
from geospatial.satellite.stac_client import CopernicusCDSEAdapter, search_sentinel2_scenes
from geospatial.soil.soilgrids import fetch_soil_properties
from geospatial.weather.nasa_power import fetch_agroclimatology_daily
from geospatial.weather.open_meteo import fetch_forecast, fetch_historical_climate
from ml.yield_prediction.sources import probe_faostat_bulk_header

SAMPLE_LAT = 11.0168
SAMPLE_LON = 76.9558
SAMPLE_BBOX = [76.94, 11.00, 76.97, 11.03]


def verify_nominatim() -> dict:
    url = "https://nominatim.openstreetmap.org/search"
    headers = {"User-Agent": "AgriSentinel-Phase2-Verifier/0.1"}
    params = {"q": "Coimbatore, Tamil Nadu, India", "format": "json", "limit": 1}
    with httpx.Client(timeout=15.0) as client:
        resp = client.get(url, params=params, headers=headers)
        resp.raise_for_status()
        results = resp.json()
    return {
        "matches": len(results),
        "top_display_name": results[0].get("display_name") if results else None,
    }


def main() -> int:
    today = date.today()
    report: dict = {
        "verified_at_utc": datetime.now(timezone.utc).isoformat(),
        "sample_location": {"name": "Coimbatore, Tamil Nadu", "lat": SAMPLE_LAT, "lon": SAMPLE_LON},
        "checks": {},
    }

    checks = [
        ("open_meteo_forecast", lambda: {
            "source": (res := fetch_forecast(SAMPLE_LAT, SAMPLE_LON, days=3))["source"],
            "daily_dates": res["data"].get("daily", {}).get("time", []),
            "et0_units": res["data"].get("daily_units", {}).get("et0_fao_evapotranspiration"),
        }),
        ("open_meteo_archive", lambda: {
            "source": (res := fetch_historical_climate(
                SAMPLE_LAT, SAMPLE_LON, date(2024, 1, 1), date(2024, 1, 5)
            ))["source"],
            "days_returned": len(res["data"].get("daily", {}).get("time", [])),
        }),
        ("nasa_power_agro", lambda: {
            "source": (res := fetch_agroclimatology_daily(
                SAMPLE_LAT, SAMPLE_LON, date(2024, 1, 1), date(2024, 1, 5)
            ))["source"],
            "parameters": list(res["data"].get("properties", {}).get("parameter", {}).keys()),
        }),
        ("isric_soilgrids", lambda: {
            "source": (res := fetch_soil_properties(
                SAMPLE_LAT, SAMPLE_LON, cache_dir=PROJECT_ROOT / "data" / "raw" / "soilgrids_samples"
            ))["source"],
            "layers": [
                layer.get("name")
                for layer in res["data"].get("properties", {}).get("layers", [])
            ],
        }),
        ("element84_sentinel2_stac", lambda: {
            "scenes_found": len(scenes := search_sentinel2_scenes(
                SAMPLE_BBOX, today - timedelta(days=45), today, max_cloud_cover=50.0, limit=5
            )),
            "latest_scene": scenes[0] if scenes else None,
        }),
        ("copernicus_cdse_stac_public", lambda: CopernicusCDSEAdapter().probe_public_catalog()),
        ("ndma_sachet", lambda: {
            "content_type": (res := fetch_ndma_sachet_alerts(limit=5))["content_type"],
            "alert_count": res["alert_count"],
            "parse_note": res["parse_note"],
        }),
        ("osm_nominatim", verify_nominatim),
        ("faostat_bulk_head", probe_faostat_bulk_header),
    ]

    failures = 0
    for key, fn in checks:
        try:
            detail = fn()
            report["checks"][key] = {"ok": True, "detail": detail}
            print(f"[PASS] {key}")
        except Exception as exc:
            failures += 1
            report["checks"][key] = {"ok": False, "error": str(exc)}
            print(f"[FAIL] {key}: {exc}")

    out_path = PROJECT_ROOT / "data" / "metadata" / "api_verification_report.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Saved verification report to {out_path}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
