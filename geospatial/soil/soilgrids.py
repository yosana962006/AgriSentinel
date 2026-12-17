"""ISRIC SoilGrids v2.0 REST client with local caching and fair-use awareness."""

import json
from pathlib import Path
from typing import Any

import httpx

SOILGRIDS_URL = "https://rest.isric.org/soilgrids/v2.0/properties/query"
DEFAULT_PROPERTIES = ["phh2o", "soc", "clay", "sand", "silt"]
DEFAULT_DEPTHS = ["0-5cm", "5-15cm"]


def fetch_soil_properties(
    latitude: float,
    longitude: float,
    cache_dir: Path | None = None,
) -> dict[str, Any]:
    """Query SoilGrids v2.0 baseline soil properties (250 m resolution; CC BY 4.0)."""
    cache_key = f"soilgrids_{round(latitude, 4)}_{round(longitude, 4)}.json"
    if cache_dir is not None:
        cache_file = cache_dir / cache_key
        if cache_file.exists():
            return json.loads(cache_file.read_text(encoding="utf-8"))

    params: list[tuple[str, str | float]] = [
        ("lon", longitude),
        ("lat", latitude),
        ("value", "mean"),
    ]
    for prop in DEFAULT_PROPERTIES:
        params.append(("property", prop))
    for depth in DEFAULT_DEPTHS:
        params.append(("depth", depth))

    with httpx.Client(timeout=45.0) as client:
        response = client.get(SOILGRIDS_URL, params=params)
        response.raise_for_status()
        payload = response.json()

    result = {
        "source": "ISRIC SoilGrids v2.0",
        "license": "CC BY 4.0 (5 requests/min fair-use)",
        "spatial_resolution": "250 m",
        "measurement_type": "reconstructed_estimate",
        "limitations": [
            "Predicted static soil baseline; does not measure real-time field NPK or recent fertilization."
        ],
        "data": payload,
    }
    if cache_dir is not None:
        cache_dir.mkdir(parents=True, exist_ok=True)
        (cache_dir / cache_key).write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result
