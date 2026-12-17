"""ISRIC SoilGrids v2.0 REST client with local caching and unit normalization."""

import json
from pathlib import Path
from typing import Any, Optional

import httpx

SOILGRIDS_URL = "https://rest.isric.org/soilgrids/v2.0/properties/query"
DEFAULT_PROPERTIES = ["phh2o", "soc", "clay", "sand", "silt"]
DEFAULT_DEPTHS = ["0-5cm", "5-15cm"]


def _classify_usda_texture(sand_pct: float, silt_pct: float, clay_pct: float) -> str:
    """Estimate broad USDA soil texture class from sand/silt/clay percentages."""
    if clay_pct >= 40:
        if sand_pct <= 45 and silt_pct < 40:
            return "Clay"
        return "Sandy Clay" if sand_pct > 45 else "Silty Clay"
    if clay_pct >= 27:
        if sand_pct > 45:
            return "Sandy Clay Loam"
        if sand_pct < 20:
            return "Silty Clay Loam"
        return "Clay Loam"
    if silt_pct >= 50 and clay_pct < 27:
        return "Silt Loam" if clay_pct >= 12 or sand_pct >= 20 else "Silt"
    if sand_pct >= 85:
        return "Sand"
    if sand_pct >= 70:
        return "Loamy Sand"
    if sand_pct >= 43 and clay_pct < 20:
        return "Sandy Loam"
    return "Loam"


def summarize_soilgrids_payload(raw_response: dict[str, Any]) -> dict[str, Any]:
    """Convert SoilGrids mapped units into human-readable topsoil (0-15 cm) averages."""
    layers = raw_response.get("data", {}).get("properties", {}).get("layers", [])
    means: dict[str, Optional[float]] = {}

    for layer in layers:
        name = layer.get("name")
        d_factor = layer.get("unit_measure", {}).get("d_factor") or 1
        vals = []
        for depth in layer.get("depths", []):
            mean_val = depth.get("values", {}).get("mean")
            if mean_val is not None:
                vals.append(float(mean_val) / float(d_factor))
        means[name] = round(sum(vals) / len(vals), 2) if vals else None

    sand = means.get("sand")
    silt = means.get("silt")
    clay = means.get("clay")
    texture_class = None
    if sand is not None and silt is not None and clay is not None:
        total = sand + silt + clay
        if total > 0:
            texture_class = _classify_usda_texture(
                sand * 100.0 / total, silt * 100.0 / total, clay * 100.0 / total
            )

    return {
        "depth_interval": "0-15 cm mean",
        "ph_h2o": means.get("phh2o"),
        "soil_organic_carbon_g_kg": means.get("soc"),
        "sand_pct": sand,
        "silt_pct": silt,
        "clay_pct": clay,
        "estimated_texture_class": texture_class,
        "npk_live_available": False,
    }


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
