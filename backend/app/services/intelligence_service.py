"""Field and location intelligence aggregation service (Phase 3)."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

from geospatial.hazards.ndma_sachet import fetch_ndma_sachet_alerts, filter_alerts_for_location
from geospatial.satellite.stac_client import search_sentinel2_scenes
from geospatial.soil.soilgrids import fetch_soil_properties, summarize_soilgrids_payload
from geospatial.weather.nasa_power import fetch_agroclimatology_daily
from geospatial.weather.open_meteo import fetch_forecast, fetch_historical_climate

PROJECT_ROOT = Path(__file__).resolve().parents[3]
SOIL_CACHE_DIR = PROJECT_ROOT / "data" / "raw" / "soilgrids_cache"


def _bbox_around_point(lat: float, lon: float, delta_deg: float = 0.015) -> list[float]:
    return [
        round(lon - delta_deg, 5),
        round(lat - delta_deg, 5),
        round(lon + delta_deg, 5),
        round(lat + delta_deg, 5),
    ]


def _safe_call(fn):
    try:
        return True, fn(), None
    except Exception as exc:
        return False, None, str(exc)


def _summarize_nasa_power(raw: dict[str, Any]) -> dict[str, Any]:
    params = raw.get("data", {}).get("properties", {}).get("parameter", {})

    def valid_vals(key: str) -> list[float]:
        series = params.get(key, {})
        return [float(v) for v in series.values() if v is not None and float(v) > -900.0]

    temps = valid_vals("T2M")
    precip = valid_vals("PRECTOTCORR")
    solar = valid_vals("ALLSKY_SFC_SW_DWN")
    rh = valid_vals("RH2M")

    return {
        "days_observed": len(temps),
        "mean_temp_c": round(sum(temps) / len(temps), 2) if temps else None,
        "total_precip_mm": round(sum(precip), 2) if precip else None,
        "mean_solar_mj_m2_day": round(sum(solar) / len(solar), 2) if solar else None,
        "mean_rel_humidity_pct": round(sum(rh) / len(rh), 1) if rh else None,
    }


def _summarize_open_meteo_archive(raw: dict[str, Any]) -> dict[str, Any]:
    daily = raw.get("data", {}).get("daily", {})
    dates = daily.get("time") or []
    temps = [v for v in (daily.get("temperature_2m_mean") or []) if v is not None]
    rain = [v for v in (daily.get("precipitation_sum") or []) if v is not None]
    et0 = [v for v in (daily.get("et0_fao_evapotranspiration") or []) if v is not None]

    series = [
        {
            "date": d,
            "temp_mean_c": (daily.get("temperature_2m_mean") or [None] * len(dates))[idx],
            "precip_mm": (daily.get("precipitation_sum") or [None] * len(dates))[idx],
            "et0_mm": (daily.get("et0_fao_evapotranspiration") or [None] * len(dates))[idx],
        }
        for idx, d in enumerate(dates)
    ]

    return {
        "days_returned": len(dates),
        "mean_temp_c": round(sum(temps) / len(temps), 2) if temps else None,
        "total_precip_mm": round(sum(rain), 2) if rain else None,
        "total_et0_mm": round(sum(et0), 2) if et0 else None,
        "daily_series": series,
    }


def build_location_intelligence(
    latitude: float,
    longitude: float,
    start_date: date,
    end_date: date,
    bbox: Optional[list[float]] = None,
    state: Optional[str] = None,
    district: Optional[str] = None,
) -> dict[str, Any]:
    """Assemble live weather, historical climate, soil, satellite inventory, and official hazards."""
    today = date.today()
    effective_bbox = bbox or _bbox_around_point(latitude, longitude)

    archive_end = min(end_date, today - timedelta(days=3))
    archive_start = min(start_date, archive_end)
    power_end = min(end_date, today - timedelta(days=4))
    power_start = min(start_date, power_end)
    sat_end = min(end_date, today)
    sat_start = min(start_date, sat_end)

    with ThreadPoolExecutor(max_workers=6) as pool:
        f_forecast = pool.submit(_safe_call, lambda: fetch_forecast(latitude, longitude, days=7))
        f_archive = pool.submit(
            _safe_call,
            lambda: fetch_historical_climate(latitude, longitude, archive_start, archive_end),
        )
        f_power = pool.submit(
            _safe_call,
            lambda: fetch_agroclimatology_daily(latitude, longitude, power_start, power_end),
        )
        f_soil = pool.submit(
            _safe_call,
            lambda: fetch_soil_properties(latitude, longitude, cache_dir=SOIL_CACHE_DIR),
        )
        f_sat = pool.submit(
            _safe_call,
            lambda: search_sentinel2_scenes(
                effective_bbox, sat_start, sat_end, max_cloud_cover=60.0, limit=12
            ),
        )
        f_hazards = pool.submit(_safe_call, lambda: fetch_ndma_sachet_alerts(limit=50))

        ok_fc, res_fc, err_fc = f_forecast.result()
        ok_ar, res_ar, err_ar = f_archive.result()
        ok_pw, res_pw, err_pw = f_power.result()
        ok_so, res_so, err_so = f_soil.result()
        ok_sa, res_sa, err_sa = f_sat.result()
        ok_hz, res_hz, err_hz = f_hazards.result()

    weather_block: dict[str, Any]
    if ok_fc and res_fc:
        om_data = res_fc["data"]
        daily = om_data.get("daily", {})
        fc_dates = daily.get("time") or []
        rain_list = daily.get("precipitation_sum") or []
        et0_list = daily.get("et0_fao_evapotranspiration") or []
        tmax_list = daily.get("temperature_2m_max") or []
        tmin_list = daily.get("temperature_2m_min") or []
        prob_list = daily.get("precipitation_probability_max") or []
        wind_list = daily.get("wind_speed_10m_max") or []

        daily_forecast = [
            {
                "date": d,
                "temp_max_c": tmax_list[i] if i < len(tmax_list) else None,
                "temp_min_c": tmin_list[i] if i < len(tmin_list) else None,
                "precipitation_mm": rain_list[i] if i < len(rain_list) else None,
                "precip_probability_pct": prob_list[i] if i < len(prob_list) else None,
                "et0_mm": et0_list[i] if i < len(et0_list) else None,
                "wind_max_kmh": wind_list[i] if i < len(wind_list) else None,
            }
            for i, d in enumerate(fc_dates)
        ]

        rain_sum_7d = round(sum(v for v in rain_list if v is not None), 2)
        et0_sum_7d = round(sum(v for v in et0_list if v is not None), 2)

        weather_block = {
            "available": True,
            "current": om_data.get("current", {}),
            "daily_forecast": daily_forecast,
            "seven_day_rain_mm": rain_sum_7d,
            "seven_day_et0_mm": et0_sum_7d,
            "evidence": {
                "data_source": "Open-Meteo Weather Forecast API",
                "source_url": "https://api.open-meteo.com/v1/forecast",
                "acquisition_timestamp": datetime.now(timezone.utc).isoformat(),
                "spatial_resolution": "~9-25 km gridded NWP",
                "geographic_scope": "point_grid",
                "measurement_type": "reconstructed_estimate",
                "limitations": [
                    "Gridded weather model output; local convective rainfall may differ from field gauge readings."
                ],
            },
        }
    else:
        weather_block = {"available": False, "error": err_fc}

    climate_block: dict[str, Any] = {
        "requested_range": {"start_date": start_date.isoformat(), "end_date": end_date.isoformat()},
        "era5_archive": (
            {
                "available": True,
                "effective_range": {
                    "start_date": archive_start.isoformat(),
                    "end_date": archive_end.isoformat(),
                },
                "summary": _summarize_open_meteo_archive(res_ar),
                "evidence": {
                    "data_source": "Open-Meteo Historical Weather API (ERA5)",
                    "source_url": "https://archive-api.open-meteo.com/v1/archive",
                    "spatial_resolution": "~9-25 km reanalysis grid",
                    "measurement_type": "reconstructed_estimate",
                },
            }
            if ok_ar and res_ar
            else {"available": False, "error": err_ar}
        ),
        "nasa_power": (
            {
                "available": True,
                "effective_range": {
                    "start_date": power_start.isoformat(),
                    "end_date": power_end.isoformat(),
                },
                "summary": _summarize_nasa_power(res_pw),
                "evidence": {
                    "data_source": "NASA POWER Agroclimatology (AG)",
                    "source_url": "https://power.larc.nasa.gov/api/temporal/daily/point",
                    "spatial_resolution": "0.5 deg x 0.625 deg (~50 km)",
                    "measurement_type": "reconstructed_estimate",
                },
            }
            if ok_pw and res_pw
            else {"available": False, "error": err_pw}
        ),
    }

    soil_block: dict[str, Any]
    if ok_so and res_so:
        soil_block = {
            "available": True,
            "summary": summarize_soilgrids_payload(res_so),
            "evidence": {
                "data_source": "ISRIC SoilGrids v2.0",
                "source_url": "https://rest.isric.org/soilgrids/v2.0/properties/query",
                "spatial_resolution": "250 m",
                "geographic_scope": "point_grid",
                "measurement_type": "reconstructed_estimate",
                "limitations": res_so.get("limitations", []),
            },
        }
    else:
        soil_block = {"available": False, "error": err_so}

    satellite_block: dict[str, Any]
    if ok_sa and res_sa is not None:
        satellite_block = {
            "available": True,
            "scene_count": len(res_sa),
            "scenes": res_sa,
            "evidence": {
                "data_source": "Element84 Earth Search STAC (Sentinel-2 L2A)",
                "source_url": "https://earth-search.aws.element84.com/v1",
                "spatial_resolution": "10 m - 20 m",
                "geographic_scope": "field",
                "measurement_type": "direct_observation",
                "limitations": [
                    "Optical scenes filtered to <= 60% tile cloud cover; pixel-level SCL masking applied in Phase 4."
                ],
            },
        }
    else:
        satellite_block = {"available": False, "error": err_sa}

    hazards_block: dict[str, Any]
    if ok_hz and res_hz:
        all_alerts = res_hz.get("alerts", [])
        nearby = filter_alerts_for_location(
            all_alerts,
            latitude=latitude,
            longitude=longitude,
            state=state,
            district=district,
        )
        hazards_block = {
            "available": True,
            "total_india_alerts": len(all_alerts),
            "nearby_alert_count": len(nearby),
            "nearby_alerts": nearby,
            "evidence": {
                "data_source": "NDMA SACHET (Official India CAP Alerts)",
                "source_url": res_hz.get("portal_url"),
                "acquisition_timestamp": datetime.now(timezone.utc).isoformat(),
                "spatial_resolution": "District / State CAP Polygons",
                "geographic_scope": "district",
                "measurement_type": "official_warning",
                "limitations": [
                    "Official public alerts from NDMA/IMD/SDMAs; AgriSentinel does not generate independent disaster predictions."
                ],
            },
        }
    else:
        hazards_block = {"available": False, "error": err_hz}

    return {
        "coordinates": {"latitude": latitude, "longitude": longitude},
        "bbox": effective_bbox,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "weather": weather_block,
        "climate_history": climate_block,
        "soil": soil_block,
        "satellite_availability": satellite_block,
        "hazards": hazards_block,
    }
