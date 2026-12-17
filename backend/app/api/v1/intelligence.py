"""Location and field-specific multi-source intelligence endpoints."""

from datetime import date, timedelta
import json
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from shapely.geometry import shape
from sqlalchemy.orm import Session

from backend.app.core.security import get_current_user
from backend.app.database.models import Field, User
from backend.app.database.session import get_db
from backend.app.services.intelligence_service import build_location_intelligence

router = APIRouter(tags=["intelligence"])


@router.get("/intelligence/point")
def get_point_intelligence(
    lat: float = Query(..., ge=-90.0, le=90.0),
    lon: float = Query(..., ge=-180.0, le=180.0),
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    state: Optional[str] = None,
    district: Optional[str] = None,
) -> dict[str, Any]:
    """Retrieve live weather, historical climate, soil, satellite inventory, and hazards for any map coordinate."""
    today = date.today()
    eff_end = end_date or today
    eff_start = start_date or (eff_end - timedelta(days=30))
    if eff_start > eff_end:
        raise HTTPException(status_code=422, detail="start_date must be on or before end_date.")

    return build_location_intelligence(
        latitude=lat,
        longitude=lon,
        start_date=eff_start,
        end_date=eff_end,
        state=state,
        district=district,
    )


@router.get("/fields/{field_id}/intelligence")
def get_field_intelligence(
    field_id: int,
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    """Retrieve field-specific agricultural intelligence scoped to an authenticated user's polygon."""
    field = db.get(Field, field_id)
    if field is None or field.owner_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Field not found.")

    today = date.today()
    eff_end = end_date or today
    eff_start = start_date or (eff_end - timedelta(days=30))
    if eff_start > eff_end:
        raise HTTPException(status_code=422, detail="start_date must be on or before end_date.")

    geom = shape(json.loads(field.geometry_geojson))
    minx, miny, maxx, maxy = geom.bounds

    report = build_location_intelligence(
        latitude=field.centroid_lat,
        longitude=field.centroid_lon,
        start_date=eff_start,
        end_date=eff_end,
        bbox=[round(minx, 6), round(miny, 6), round(maxx, 6), round(maxy, 6)],
        state=field.state,
        district=field.district,
    )
    report["field"] = {
        "id": field.id,
        "name": field.name,
        "crop_type": field.crop_type,
        "season": field.season,
        "sowing_date": field.sowing_date.isoformat() if field.sowing_date else None,
        "state": field.state,
        "district": field.district,
        "area_hectares": field.area_hectares,
        "area_acres": round(field.area_hectares * 2.47105, 4),
    }
    return report
