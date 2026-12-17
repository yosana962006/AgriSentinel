"""Sentinel STAC discovery client (Element84 Earth Search + optional Copernicus CDSE)."""

from datetime import date
from typing import Any, Optional

import httpx
from pystac_client import Client

EARTH_SEARCH_STAC_URL = "https://earth-search.aws.element84.com/v1"
CDSE_STAC_URL = "https://stac.dataspace.copernicus.eu/v1"


def search_sentinel2_scenes(
    bbox: list[float],
    start_date: date,
    end_date: date,
    max_cloud_cover: float = 40.0,
    limit: int = 10,
) -> list[dict[str, Any]]:
    """Search keyless Sentinel-2 L2A Cloud-Optimized GeoTIFF scenes over a bounding box."""
    catalog = Client.open(EARTH_SEARCH_STAC_URL)
    search = catalog.search(
        collections=["sentinel-2-l2a"],
        bbox=bbox,
        datetime=f"{start_date.isoformat()}T00:00:00Z/{end_date.isoformat()}T23:59:59Z",
        query={"eo:cloud_cover": {"lt": max_cloud_cover}},
        max_items=limit,
    )
    items = []
    for item in search.items():
        items.append(
            {
                "id": item.id,
                "datetime": item.datetime.isoformat() if item.datetime else None,
                "cloud_cover_pct": item.properties.get("eo:cloud_cover"),
                "platform": item.properties.get("platform"),
                "assets": {
                    band: item.assets[band].href
                    for band in ("green", "red", "rededge1", "nir", "swir16", "scl")
                    if band in item.assets
                },
            }
        )
    return items


class CopernicusCDSEAdapter:
    """Modular adapter for optional Copernicus Data Space Ecosystem OAuth2 downloads."""

    TOKEN_URL = (
        "https://identity.dataspace.copernicus.eu/auth/realms/CDSE/protocol/openid-connect/token"
    )

    def __init__(self, username: Optional[str] = None, password: Optional[str] = None) -> None:
        self.username = username
        self.password = password

    def is_configured(self) -> bool:
        return bool(self.username and self.password)

    def probe_public_catalog(self) -> dict[str, Any]:
        with httpx.Client(timeout=15.0) as client:
            resp = client.get(CDSE_STAC_URL)
            resp.raise_for_status()
            data = resp.json()
        return {
            "id": data.get("id"),
            "title": data.get("title"),
            "authenticated_downloads_configured": self.is_configured(),
        }
