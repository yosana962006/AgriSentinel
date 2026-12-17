"""Field-specific crop health trend and anomaly analyzer using Sentinel-2 observations."""

from datetime import date
from typing import Any

import numpy as np


def _health_band_from_ndvi(ndvi_mean: float | None) -> str:
    if ndvi_mean is None:
        return "unavailable"
    if ndvi_mean >= 0.60:
        return "dense_vigorous_vegetation"
    if ndvi_mean >= 0.35:
        return "moderate_active_vegetation"
    if ndvi_mean >= 0.18:
        return "sparse_or_early_canopy"
    return "bare_soil_or_severe_stress"


def analyze_field_crop_health(observations: list[dict[str, Any]]) -> dict[str, Any]:
    """Compare the latest usable Sentinel-2 observation against the field's own historical memory."""
    ordered = sorted(
        observations,
        key=lambda obs: obs.get("acquisition_date") or "",
    )
    usable = [
        obs
        for obs in ordered
        if obs.get("quality", {}).get("usable_for_decision")
        and obs.get("indices", {}).get("ndvi", {}).get("mean") is not None
    ]

    if not ordered:
        return {
            "status": "no_observations",
            "canopy_condition": "unavailable",
            "usable_observation_count": 0,
            "total_observation_count": 0,
            "latest_usable_date": None,
            "baseline_ndvi_mean": None,
            "delta_ndvi": None,
            "ndvi_slope_per_week": None,
            "confidence": "none",
            "explanation": "No Sentinel-2 L2A acquisitions found in the selected date window.",
            "recommendations": [
                "Expand the date window or check Copernicus CDSE Sentinel-1 SAR when persistent cloud cover blocks optical acquisitions."
            ],
        }

    if not usable:
        return {
            "status": "insufficient_clear_evidence",
            "canopy_condition": "unavailable",
            "usable_observation_count": 0,
            "total_observation_count": len(ordered),
            "latest_usable_date": None,
            "baseline_ndvi_mean": None,
            "delta_ndvi": None,
            "ndvi_slope_per_week": None,
            "confidence": "insufficient",
            "explanation": (
                f"{len(ordered)} Sentinel-2 scene(s) were inspected, but all failed SCL cloud/shadow "
                "quality thresholds inside the field boundary. No vegetation index was fabricated."
            ),
            "recommendations": [
                "Wait for the next clear Sentinel-2 overpass (~5-day revisit) or inspect recent rainfall/weather."
            ],
        }

    latest = usable[-1]
    latest_ndvi = float(latest["indices"]["ndvi"]["mean"])
    latest_ndmi = latest["indices"]["ndmi"].get("mean")
    latest_quality = latest["quality"]
    canopy_condition = _health_band_from_ndvi(latest_ndvi)

    if len(usable) == 1:
        return {
            "status": "single_observation_only",
            "canopy_condition": canopy_condition,
            "usable_observation_count": 1,
            "total_observation_count": len(ordered),
            "latest_usable_date": latest.get("acquisition_date"),
            "baseline_ndvi_mean": None,
            "delta_ndvi": None,
            "ndvi_slope_per_week": None,
            "confidence": latest_quality.get("confidence_tier", "medium"),
            "explanation": (
                f"Single clear Sentinel-2 observation on {latest.get('acquisition_date')} "
                f"(NDVI mean {latest_ndvi:.3f}). At least 2 clear acquisitions are required for trend detection."
            ),
            "recommendations": [
                "Sync a wider historical date range (e.g., 60–90 days) to establish a field-specific baseline."
            ],
        }

    prior = usable[:-1]
    prior_ndvis = [float(o["indices"]["ndvi"]["mean"]) for o in prior]
    baseline_mean = round(float(np.mean(prior_ndvis)), 4)
    delta_ndvi = round(latest_ndvi - baseline_mean, 4)

    # Linear trend slope (NDVI units per 7 days) over usable observations
    days_x = []
    ndvi_y = []
    t0 = date.fromisoformat(usable[0]["acquisition_date"])
    for obs in usable:
        d = date.fromisoformat(obs["acquisition_date"])
        days_x.append((d - t0).days / 7.0)
        ndvi_y.append(float(obs["indices"]["ndvi"]["mean"]))

    slope_per_week: float | None = None
    if len(set(days_x)) >= 2:
        slope_per_week = round(float(np.polyfit(days_x, ndvi_y, 1)[0]), 4)

    prior_std = float(np.std(prior_ndvis)) if len(prior_ndvis) >= 2 else 0.0
    z_score = (latest_ndvi - baseline_mean) / prior_std if prior_std > 0.02 else None

    if delta_ndvi <= -0.10 or (z_score is not None and z_score <= -1.5 and delta_ndvi <= -0.06):
        status = "anomaly_drop"
        explanation = (
            f"Unusual vegetation drop detected on {latest.get('acquisition_date')}: "
            f"NDVI ({latest_ndvi:.3f}) is {abs(delta_ndvi):.3f} below the field's prior clear mean ({baseline_mean:.3f})."
        )
        recommendations = [
            "Inspect the field directly for moisture stress, nutrient deficiency, pest damage, or recent harvesting.",
            "Cross-check NDMI moisture trend and 7-day rainfall/ET0 before scheduling irrigation.",
        ]
    elif delta_ndvi <= -0.05 or (slope_per_week is not None and slope_per_week <= -0.03):
        status = "watch_decline"
        explanation = (
            f"Mild negative vegetation shift on {latest.get('acquisition_date')} "
            f"(NDVI {latest_ndvi:.3f} vs. prior baseline {baseline_mean:.3f}; delta {delta_ndvi:+.3f})."
        )
        recommendations = [
            "Monitor next Sentinel-2 acquisition and check crop growth stage (senescence vs. stress)."
        ]
    elif delta_ndvi >= 0.05 or (slope_per_week is not None and slope_per_week >= 0.025):
        status = "improving"
        explanation = (
            f"Vegetation vigor is increasing (NDVI {latest_ndvi:.3f}, {delta_ndvi:+.3f} vs. prior baseline {baseline_mean:.3f})."
        )
        recommendations = ["Continue routine field monitoring."]
    else:
        status = "stable"
        explanation = (
            f"Canopy condition is stable relative to field history (NDVI {latest_ndvi:.3f} vs. prior {baseline_mean:.3f})."
        )
        recommendations = ["No unusual spectral anomaly detected in clear Sentinel-2 pixels."]

    if latest_ndmi is not None and latest_ndmi < 0.0 and latest_ndvi >= 0.25:
        recommendations.append(
            f"Canopy moisture index NDMI is low ({latest_ndmi:.3f}); verify soil moisture and irrigation schedule."
        )

    return {
        "status": status,
        "canopy_condition": canopy_condition,
        "usable_observation_count": len(usable),
        "total_observation_count": len(ordered),
        "latest_usable_date": latest.get("acquisition_date"),
        "baseline_ndvi_mean": baseline_mean,
        "delta_ndvi": delta_ndvi,
        "ndvi_slope_per_week": slope_per_week,
        "confidence": latest_quality.get("confidence_tier", "medium"),
        "explanation": explanation,
        "recommendations": recommendations,
    }
