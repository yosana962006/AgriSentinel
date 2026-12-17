"""Geocoding and reverse-geocoding endpoints via OpenStreetMap Nominatim."""

import re
import threading
import time
from typing import Any

from fastapi import APIRouter, HTTPException, Query
import httpx

router = APIRouter(prefix="/geo", tags=["geocoding"])

NOMINATIM_SEARCH_URL = "https://nominatim.openstreetmap.org/search"
NOMINATIM_REVERSE_URL = "https://nominatim.openstreetmap.org/reverse"
USER_AGENT = "AgriSentinel/0.1 (Agricultural Decision Support)"

_RATE_LOCK = threading.Lock()
_LAST_REQUEST_TS = 0.0
_CACHE: dict[str, tuple[float, Any]] = {}
_CACHE_TTL_SECONDS = 3600.0

_COORD_RE = re.compile(r"^\s*(-?\d+(?:\.\d+)?)\s*[,;\s]\s*(-?\d+(?:\.\d+)?)\s*$")


def _respect_nominatim_rate_limit() -> None:
    global _LAST_REQUEST_TS
    with _RATE_LOCK:
        elapsed = time.monotonic() - _LAST_REQUEST_TS
        if elapsed < 1.05:
            time.sleep(1.05 - elapsed)
        _LAST_REQUEST_TS = time.monotonic()


def _get_cached(key: str) -> Any | None:
    entry = _CACHE.get(key)
    if entry and (time.monotonic() - entry[0]) < _CACHE_TTL_SECONDS:
        return entry[1]
    return None


@router.get("/search")
def geocode_location(
    q: str = Query(..., min_length=2, max_length=200, description="Village, town, district, state, PIN code, or 'lat, lon'"),
    limit: int = Query(default=5, ge=1, le=10),
) -> dict[str, Any]:
    """Resolve coordinates or Indian/global place names using OSM Nominatim."""
    match = _COORD_RE.match(q)
    if match:
        lat = float(match.group(1))
        lon = float(match.group(2))
        if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
            raise HTTPException(status_code=422, detail="Coordinates out of valid WGS84 range.")
        return {
            "query": q,
            "source": "Direct Coordinate Input",
            "results": [
                {
                    "display_name": f"Coordinates ({lat:.5f}, {lon:.5f})",
                    "lat": lat,
                    "lon": lon,
                    "type": "coordinates",
                    "state": None,
                    "district": None,
                    "postcode": None,
                }
            ],
        }

    cache_key = f"search:{q.strip().lower()}:{limit}"
    cached = _get_cached(cache_key)
    if cached is not None:
        return cached

    _respect_nominatim_rate_limit()
    params = {
        "q": q.strip(),
        "format": "jsonv2",
        "addressdetails": 1,
        "limit": limit,
    }
    try:
        with httpx.Client(timeout=15.0) as client:
            resp = client.get(NOMINATIM_SEARCH_URL, params=params, headers={"User-Agent": USER_AGENT})
            resp.raise_for_status()
            items = resp.json()
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Geocoding service unavailable: {exc}")

    results = []
    for item in items:
        addr = item.get("address") or {}
        results.append(
            {
                "display_name": item.get("display_name"),
                "lat": float(item["lat"]),
                "lon": float(item["lon"]),
                "type": item.get("type"),
                "state": addr.get("state"),
                "district": addr.get("state_district") or addr.get("county"),
                "postcode": addr.get("postcode"),
            }
        )

    payload = {
        "query": q,
        "source": "OpenStreetMap Nominatim (ODbL 1.0)",
        "results": results,
    }
    _CACHE[cache_key] = (time.monotonic(), payload)
    return payload


@router.get("/reverse")
def reverse_geocode(
    lat: float = Query(..., ge=-90.0, le=90.0),
    lon: float = Query(..., ge=-180.0, le=180.0),
) -> dict[str, Any]:
    """Reverse-geocode a field centroid to suggest state, district, and locality."""
    cache_key = f"rev:{round(lat, 4)}:{round(lon, 4)}"
    cached = _get_cached(cache_key)
    if cached is not None:
        return cached

    _respect_nominatim_rate_limit()
    params = {"lat": lat, "lon": lon, "format": "jsonv2", "addressdetails": 1}
    try:
        with httpx.Client(timeout=15.0) as client:
            resp = client.get(NOMINATIM_REVERSE_URL, params=params, headers={"User-Agent": USER_AGENT})
            resp.raise_for_status()
            item = resp.json()
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Reverse geocoding unavailable: {exc}")

    addr = item.get("address") or {}
    payload = {
        "source": "OpenStreetMap Nominatim (ODbL 1.0)",
        "display_name": item.get("display_name"),
        "locality": addr.get("village") or addr.get("town") or addr.get("city") or addr.get("suburb"),
        "district": addr.get("state_district") or addr.get("county"),
        "state": addr.get("state"),
        "postcode": addr.get("postcode"),
    }
    _CACHE[cache_key] = (time.monotonic(), payload)
    return payload
