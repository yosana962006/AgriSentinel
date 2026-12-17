"""Open-Meteo Weather Forecast and Historical Climate client (keyless, CC BY 4.0)."""

from datetime import date
from typing import Any

import httpx

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"


def fetch_forecast(latitude: float, longitude: float, days: int = 7) -> dict[str, Any]:
    """Fetch daily forecast including FAO-56 reference evapotranspiration (ET0)."""
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "forecast_days": days,
        "timezone": "auto",
        "current": "temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m",
        "daily": ",".join(
            [
                "temperature_2m_max",
                "temperature_2m_min",
                "precipitation_sum",
                "precipitation_probability_max",
                "et0_fao_evapotranspiration",
                "wind_speed_10m_max",
            ]
        ),
    }
    with httpx.Client(timeout=20.0) as client:
        response = client.get(FORECAST_URL, params=params)
        response.raise_for_status()
        payload = response.json()

    return {
        "source": "Open-Meteo Forecast API",
        "license": "CC BY 4.0 (Non-commercial free tier)",
        "spatial_resolution": "~9-25 km gridded NWP",
        "measurement_type": "reconstructed_estimate",
        "data": payload,
    }


def fetch_historical_climate(
    latitude: float,
    longitude: float,
    start_date: date,
    end_date: date,
) -> dict[str, Any]:
    """Fetch historical ERA5-backed daily temperature, rainfall, and ET0."""
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "timezone": "auto",
        "daily": "temperature_2m_mean,precipitation_sum,et0_fao_evapotranspiration",
    }
    with httpx.Client(timeout=20.0) as client:
        response = client.get(ARCHIVE_URL, params=params)
        response.raise_for_status()
        payload = response.json()

    return {
        "source": "Open-Meteo Historical Weather API",
        "license": "CC BY 4.0",
        "spatial_resolution": "~9-25 km reanalysis grid",
        "measurement_type": "reconstructed_estimate",
        "data": payload,
    }
