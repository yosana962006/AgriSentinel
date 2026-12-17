"""Satellite-based crop health monitoring endpoints (Phase 4)."""

from datetime import date, timedelta
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from backend.app.core.security import get_current_user
from backend.app.database.models import Field, User
from backend.app.database.session import get_db
from backend.app.services.crop_health_service import get_or_sync_field_crop_health

router = APIRouter(tags=["crop-health"])


@router.get("/fields/{field_id}/crop-health")
def get_field_crop_health(
    field_id: int,
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    sync: bool = Query(default=True, description="Query STAC and extract any uncached Sentinel-2 scenes"),
    max_scenes: int = Query(default=8, ge=1, le=20),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    """Extract and analyze cloud-masked Sentinel-2 NDVI, NDWI, NDMI, and NDRE for a saved field."""
    field = db.get(Field, field_id)
    if field is None or field.owner_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Field not found.")

    today = date.today()
    eff_end = end_date or today
    eff_start = start_date or (eff_end - timedelta(days=60))
    if eff_start > eff_end:
        raise HTTPException(status_code=422, detail="start_date must be on or before end_date.")

    try:
        return get_or_sync_field_crop_health(
            db=db,
            field=field,
            start_date=eff_start,
            end_date=eff_end,
            sync=sync,
            max_scenes=max_scenes,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Sentinel-2 crop health extraction failed: {exc}",
        )
