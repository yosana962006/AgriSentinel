"""Official natural hazard alert endpoints sourced from NDMA SACHET."""

from typing import Any

from fastapi import APIRouter, HTTPException, Query

from geospatial.hazards.ndma_sachet import fetch_ndma_sachet_alerts, filter_alerts_for_location

router = APIRouter(prefix="/hazards", tags=["hazards"])


@router.get("/india")
def list_india_hazards(
    lat: float | None = Query(default=None, ge=-90.0, le=90.0),
    lon: float | None = Query(default=None, ge=-180.0, le=180.0),
    state: str | None = None,
    district: str | None = None,
    limit: int = Query(default=50, ge=1, le=100),
) -> dict[str, Any]:
    """Retrieve active official NDMA SACHET / IMD alerts with optional proximity matching."""
    try:
        data = fetch_ndma_sachet_alerts(limit=limit)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"NDMA SACHET unavailable: {exc}")

    nearby = []
    if lat is not None and lon is not None:
        nearby = filter_alerts_for_location(
            data["alerts"],
            latitude=lat,
            longitude=lon,
            state=state,
            district=district,
        )

    return {
        "source": data["source"],
        "portal_url": data["portal_url"],
        "measurement_type": "official_warning",
        "disclaimer": (
            "Official public warnings issued by NDMA, IMD, CWC, and SDMAs. "
            "AgriSentinel does not issue independent disaster predictions."
        ),
        "total_active_alerts": data["alert_count"],
        "nearby_alerts": nearby,
        "alerts": data["alerts"],
    }
