"""NDMA SACHET India Common Alerting Protocol (CAP) live alert client."""

import math
from typing import Any, Optional

import httpx

SACHET_ALERTS_JSON_URL = "https://sachet.ndma.gov.in/cap_public_website/FetchAllAlertDetails"
SACHET_PORTAL_URL = "https://sachet.ndma.gov.in/"
SACHET_CAP_XML_BASE = "https://sachet.ndma.gov.in/cap_public_website/FetchXMLFile"


def _parse_centroid(raw_centroid: Optional[str]) -> tuple[Optional[float], Optional[float]]:
    """Parse SACHET 'lon,lat' string into (lat, lon)."""
    if not raw_centroid or "," not in raw_centroid:
        return None, None
    try:
        lon_str, lat_str = raw_centroid.split(",", 1)
        return round(float(lat_str.strip()), 6), round(float(lon_str.strip()), 6)
    except (TypeError, ValueError):
        return None, None


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r_km = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = (
        math.sin(d_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    )
    return 2 * r_km * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def fetch_ndma_sachet_alerts(limit: int = 50) -> dict[str, Any]:
    """Fetch official active public disaster and weather alerts from NDMA SACHET."""
    headers = {"User-Agent": "AgriSentinel/0.1 (Agricultural Decision Support)"}
    with httpx.Client(timeout=20.0, follow_redirects=True) as client:
        response = client.get(SACHET_ALERTS_JSON_URL, headers=headers)
        response.raise_for_status()
        content_type = response.headers.get("content-type", "")
        raw_items = response.json()

    if not isinstance(raw_items, list):
        raw_items = []

    alerts: list[dict[str, Any]] = []
    for item in raw_items[:limit]:
        lat, lon = _parse_centroid(item.get("centroid"))
        identifier = item.get("identifier")
        alerts.append(
            {
                "identifier": str(identifier) if identifier is not None else None,
                "disaster_type": item.get("disaster_type") or "Weather / Hazard Alert",
                "severity": item.get("severity") or "UNKNOWN",
                "severity_level": item.get("severity_level"),
                "severity_color": item.get("severity_color"),
                "issuing_authority": item.get("alert_source") or "NDMA / IMD / SDMA",
                "area_description": item.get("area_description") or "",
                "warning_message": item.get("warning_message") or "",
                "effective_start_time": item.get("effective_start_time"),
                "effective_end_time": item.get("effective_end_time"),
                "centroid_lat": lat,
                "centroid_lon": lon,
                "source_link": (
                    f"{SACHET_CAP_XML_BASE}?identifier={identifier}"
                    if identifier is not None
                    else SACHET_PORTAL_URL
                ),
                "portal_url": SACHET_PORTAL_URL,
            }
        )

    return {
        "source": "NDMA SACHET (Official India CAP Alerts)",
        "url": SACHET_ALERTS_JSON_URL,
        "portal_url": SACHET_PORTAL_URL,
        "content_type": content_type,
        "measurement_type": "official_warning",
        "alert_count": len(alerts),
        "alerts": alerts,
        "parse_note": None,
    }


def filter_alerts_for_location(
    alerts: list[dict[str, Any]],
    latitude: float,
    longitude: float,
    state: Optional[str] = None,
    district: Optional[str] = None,
    radius_km: float = 175.0,
) -> list[dict[str, Any]]:
    """Filter official alerts affecting a field by district/state text or centroid proximity."""
    matched: list[dict[str, Any]] = []
    state_l = (state or "").strip().lower()
    district_l = (district or "").strip().lower()

    for alert in alerts:
        area_l = (alert.get("area_description") or "").lower()
        msg_l = (alert.get("warning_message") or "").lower()
        text_hit = False
        if district_l and (district_l in area_l or district_l in msg_l):
            text_hit = True
        elif state_l and (state_l in area_l or state_l in msg_l):
            text_hit = True

        dist_km: Optional[float] = None
        c_lat = alert.get("centroid_lat")
        c_lon = alert.get("centroid_lon")
        if c_lat is not None and c_lon is not None:
            dist_km = round(_haversine_km(latitude, longitude, c_lat, c_lon), 1)

        if text_hit or (dist_km is not None and dist_km <= radius_km):
            enriched = dict(alert)
            enriched["distance_km"] = dist_km
            enriched["match_reason"] = (
                "District/State match" if text_hit else f"Within {radius_km:.0f} km centroid radius"
            )
            matched.append(enriched)

    return matched
