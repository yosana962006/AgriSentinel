"""Evidence-quality scoring for satellite crop health observations."""

from datetime import datetime, timezone
from typing import Any


def score_satellite_observation(
    acquisition_dt: datetime | None,
    tile_cloud_cover_pct: float | None,
    valid_pixel_count: int,
    total_polygon_pixels: int,
    reference_now: datetime | None = None,
) -> dict[str, Any]:
    """Evaluate observation reliability from polygon clear-pixel ratio, cloud cover, sample size, and freshness."""
    now = reference_now or datetime.now(timezone.utc)
    reasons: list[str] = []

    if total_polygon_pixels <= 0 or valid_pixel_count <= 0:
        return {
            "evidence_quality_score": 0.0,
            "confidence_tier": "unusable",
            "usable_for_decision": False,
            "valid_pixel_ratio": 0.0,
            "age_days": None,
            "reasons": ["Zero clear pixels remained inside the field boundary after SCL cloud/shadow masking."],
        }

    valid_ratio = valid_pixel_count / float(total_polygon_pixels)
    score = 1.0

    # 1. Polygon clear-pixel fraction (primary local quality signal)
    if valid_ratio < 0.30:
        score -= 0.55
        reasons.append(f"Only {valid_ratio * 100:.0f}% of field pixels were cloud-free.")
    elif valid_ratio < 0.65:
        score -= 0.25
        reasons.append(f"Partial cloud/shadow obstruction ({valid_ratio * 100:.0f}% clear field pixels).")
    elif valid_ratio < 0.85:
        score -= 0.10
        reasons.append(f"Minor boundary or haze masking ({valid_ratio * 100:.0f}% clear field pixels).")

    # 2. Sample pixel count check (important for tiny parcels)
    if valid_pixel_count < 4:
        score -= 0.20
        reasons.append(f"Small field sample size ({valid_pixel_count} clear 10m pixels).")

    # 3. Tile-level cloud cover context
    if tile_cloud_cover_pct is not None:
        if tile_cloud_cover_pct > 50.0:
            score -= 0.15
            reasons.append(f"High surrounding tile cloud cover ({tile_cloud_cover_pct:.1f}%).")
        elif tile_cloud_cover_pct > 25.0:
            score -= 0.05

    # 4. Observation freshness
    age_days: int | None = None
    if acquisition_dt is not None:
        acq_utc = acquisition_dt if acquisition_dt.tzinfo else acquisition_dt.replace(tzinfo=timezone.utc)
        age_days = max(0, (now - acq_utc).days)
        if age_days > 45:
            score -= 0.20
            reasons.append(f"Observation is {age_days} days old.")
        elif age_days > 21:
            score -= 0.10
            reasons.append(f"Observation is {age_days} days old.")

    score = round(max(0.0, min(1.0, score)), 3)

    if valid_ratio < 0.20 or score < 0.35:
        tier = "unusable" if valid_ratio < 0.10 else "low"
        usable = valid_ratio >= 0.20 and score >= 0.35
    elif score >= 0.78:
        tier = "high"
        usable = True
    elif score >= 0.55:
        tier = "medium"
        usable = True
    else:
        tier = "low"
        usable = True

    if not reasons:
        reasons.append("Clear field polygon with high pixel coverage and recent acquisition.")

    return {
        "evidence_quality_score": score,
        "confidence_tier": tier,
        "usable_for_decision": usable,
        "valid_pixel_ratio": round(valid_ratio, 4),
        "age_days": age_days,
        "reasons": reasons,
    }
