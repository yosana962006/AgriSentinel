"""External dataset and provider transparency endpoints."""

from fastapi import APIRouter

from backend.app.schemas.common import DataSourceInfo
from backend.app.services.source_registry import get_registered_sources

router = APIRouter(prefix="/sources", tags=["sources"])


@router.get("", response_model=list[DataSourceInfo])
def list_data_sources() -> list[DataSourceInfo]:
    """Return all registered external datasets, licenses, resolutions, and credential status."""
    return get_registered_sources()
