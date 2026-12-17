"""NASA POWER Agroclimatology API client (keyless public domain)."""

from datetime import date
from typing import Any

import httpx

POWER_DAILY_URL = "https://power.larc.nasa.gov/api/temporal/daily/point"


def fetch_agroclimatology_daily(
    latitude: float,
    longitude: float,
    start_date: date,
    end_date: date,
) -> dict[str, Any]:
    """Retrieve daily solar irradiance, temperature, humidity, and corrected rainfall."""
    params = {
        "parameters": "T2M,T2M_MAX,T2M_MIN,RH2M,PRECTOTCORR,ALLSKY_SFC_SW_DWN",
        "community": "AG",
        "longitude": longitude,
        "latitude": latitude,
        "start": start_date.strftime("%Y%m%d"),
        "end": end_date.strftime("%Y%m%d"),
        "format": "JSON",
    }
    with httpx.Client(timeout=25.0) as client:
        response = client.get(POWER_DAILY_URL, params=params)
        response.raise_for_status()
        payload = response.json()

    return {
        "source": "NASA POWER Agroclimatology (AG)",
        "license": "Public Domain (NASA)",
        "spatial_resolution": "0.5 deg x 0.625 deg (~50 km)",
        "measurement_type": "reconstructed_estimate",
        "data": payload,
    }
