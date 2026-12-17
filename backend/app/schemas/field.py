"""Field geometry validation, geodesic area calculation, and Pydantic schemas."""

from datetime import date, datetime
from typing import Any, Optional

from pydantic import BaseModel, Field as PydanticField, field_validator
from pyproj import Geod
from shapely.geometry import shape

_WGS84_GEOD = Geod(ellps="WGS84")


def validate_and_measure_polygon(geojson_geometry: dict[str, Any]) -> tuple[float, float, float]:
    """Validate a GeoJSON Polygon/MultiPolygon and return (centroid_lat, centroid_lon, area_hectares)."""
    geom_type = geojson_geometry.get("type")
    if geom_type not in {"Polygon", "MultiPolygon"}:
        raise ValueError("Field geometry must be a GeoJSON Polygon or MultiPolygon.")

    geom = shape(geojson_geometry)
    if geom.is_empty or not geom.is_valid:
        raise ValueError("Field polygon geometry is empty or invalid (self-intersecting).")

    area_sq_m, _ = _WGS84_GEOD.geometry_area_perimeter(geom)
    area_hectares = round(abs(area_sq_m) / 10_000.0, 4)
    if area_hectares <= 0:
        raise ValueError("Field polygon area must be greater than 0 hectares.")

    centroid = geom.centroid
    return round(centroid.y, 6), round(centroid.x, 6), area_hectares


class FieldCreate(BaseModel):
    """Request schema for creating a saved agricultural field."""

    name: str = PydanticField(..., min_length=2, max_length=120)
    crop_type: Optional[str] = PydanticField(default=None, max_length=80)
    season: Optional[str] = PydanticField(default=None, max_length=40)
    sowing_date: Optional[date] = None
    state: Optional[str] = PydanticField(default=None, max_length=80)
    district: Optional[str] = PydanticField(default=None, max_length=80)
    geometry: dict[str, Any]

    @field_validator("geometry")
    @classmethod
    def check_polygon(cls, value: dict[str, Any]) -> dict[str, Any]:
        validate_and_measure_polygon(value)
        return value


class FieldUpdate(BaseModel):
    """Partial update schema for saved field metadata or boundary."""

    name: Optional[str] = PydanticField(default=None, min_length=2, max_length=120)
    crop_type: Optional[str] = PydanticField(default=None, max_length=80)
    season: Optional[str] = PydanticField(default=None, max_length=40)
    sowing_date: Optional[date] = None
    state: Optional[str] = PydanticField(default=None, max_length=80)
    district: Optional[str] = PydanticField(default=None, max_length=80)
    geometry: Optional[dict[str, Any]] = None

    @field_validator("geometry")
    @classmethod
    def check_optional_polygon(cls, value: Optional[dict[str, Any]]) -> Optional[dict[str, Any]]:
        if value is not None:
            validate_and_measure_polygon(value)
        return value


class FieldResponse(BaseModel):
    """Serialized saved field with calculated geodesic area and centroid."""

    id: int
    name: str
    crop_type: Optional[str]
    season: Optional[str]
    sowing_date: Optional[date]
    state: Optional[str]
    district: Optional[str]
    geometry: dict[str, Any]
    centroid_lat: float
    centroid_lon: float
    area_hectares: float
    created_at: datetime
