"""Historical yield data source adapters (FAOSTAT bulk + optional Data.gov.in)."""

from typing import Any, Optional

import httpx

FAOSTAT_QCL_BULK_URL = (
    "https://bulks-faostat.fao.org/production/Production_Crops_Livestock_E_All_Data_(Normalized).zip"
)


def probe_faostat_bulk_header() -> dict[str, Any]:
    """Check FAOSTAT normalized bulk dataset availability without downloading the full archive."""
    with httpx.Client(timeout=20.0, follow_redirects=True) as client:
        resp = client.head(FAOSTAT_QCL_BULK_URL)
        resp.raise_for_status()
        content_length = resp.headers.get("content-length")
        last_modified = resp.headers.get("last-modified")
    return {
        "source": "FAOSTAT Crops & Livestock Products (QCL)",
        "url": FAOSTAT_QCL_BULK_URL,
        "status_code": resp.status_code,
        "content_length_bytes": int(content_length) if content_length else None,
        "last_modified": last_modified,
        "spatial_resolution": "National (India)",
    }


class DataGovInAdapter:
    """Modular client for Data.gov.in district-wise Indian crop yield resources."""

    BASE_URL = "https://api.data.gov.in/resource"

    def __init__(self, api_key: Optional[str] = None) -> None:
        self.api_key = api_key

    def is_configured(self) -> bool:
        return bool(self.api_key)

    def fetch_resource(self, resource_id: str, limit: int = 100, offset: int = 0) -> dict[str, Any]:
        if not self.api_key:
            raise RuntimeError(
                "DATA_GOV_IN_API_KEY is not configured. Register a free key on data.gov.in."
            )
        url = f"{self.BASE_URL}/{resource_id}"
        params = {
            "api-key": self.api_key,
            "format": "json",
            "limit": limit,
            "offset": offset,
        }
        with httpx.Client(timeout=20.0) as client:
            resp = client.get(url, params=params)
            resp.raise_for_status()
            return resp.json()
