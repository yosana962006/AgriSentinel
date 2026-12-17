"""User-scoped agricultural field management endpoints."""

import json

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.security import get_current_user
from backend.app.database.models import Field, User
from backend.app.database.session import get_db
from backend.app.schemas.field import (
    FieldCreate,
    FieldResponse,
    FieldUpdate,
    validate_and_measure_polygon,
)

router = APIRouter(prefix="/fields", tags=["fields"])


def _to_response(field: Field) -> FieldResponse:
    return FieldResponse(
        id=field.id,
        name=field.name,
        crop_type=field.crop_type,
        season=field.season,
        sowing_date=field.sowing_date,
        state=field.state,
        district=field.district,
        geometry=json.loads(field.geometry_geojson),
        centroid_lat=field.centroid_lat,
        centroid_lon=field.centroid_lon,
        area_hectares=field.area_hectares,
        created_at=field.created_at,
    )


@router.post("", response_model=FieldResponse, status_code=status.HTTP_201_CREATED)
def create_field(
    payload: FieldCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> FieldResponse:
    lat, lon, area_ha = validate_and_measure_polygon(payload.geometry)
    field = Field(
        owner_id=current_user.id,
        name=payload.name.strip(),
        crop_type=payload.crop_type,
        season=payload.season,
        sowing_date=payload.sowing_date,
        state=payload.state,
        district=payload.district,
        geometry_geojson=json.dumps(payload.geometry),
        centroid_lat=lat,
        centroid_lon=lon,
        area_hectares=area_ha,
    )
    db.add(field)
    db.commit()
    db.refresh(field)
    return _to_response(field)


@router.get("", response_model=list[FieldResponse])
def list_fields(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[FieldResponse]:
    rows = db.scalars(
        select(Field).where(Field.owner_id == current_user.id).order_by(Field.created_at.desc())
    ).all()
    return [_to_response(row) for row in rows]


@router.patch("/{field_id}", response_model=FieldResponse)
def update_field(
    field_id: int,
    payload: FieldUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> FieldResponse:
    field = db.get(Field, field_id)
    if field is None or field.owner_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Field not found.")

    if payload.name is not None:
        field.name = payload.name.strip()
    if payload.crop_type is not None:
        field.crop_type = payload.crop_type
    if payload.season is not None:
        field.season = payload.season
    if payload.sowing_date is not None:
        field.sowing_date = payload.sowing_date
    if payload.state is not None:
        field.state = payload.state
    if payload.district is not None:
        field.district = payload.district
    if payload.geometry is not None:
        lat, lon, area_ha = validate_and_measure_polygon(payload.geometry)
        field.geometry_geojson = json.dumps(payload.geometry)
        field.centroid_lat = lat
        field.centroid_lon = lon
        field.area_hectares = area_ha

    db.commit()
    db.refresh(field)
    return _to_response(field)


@router.delete("/{field_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_field(
    field_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    field = db.get(Field, field_id)
    if field is None or field.owner_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Field not found.")
    db.delete(field)
    db.commit()
