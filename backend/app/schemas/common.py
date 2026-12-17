"""Shared scientific integrity and evidence metadata schemas."""

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

MeasurementType = Literal[
    "direct_observation",
    "derived_index",
    "reconstructed_estimate",
    "ml_prediction",
    "official_warning",
    "rule_based_advisory",
]


class EvidenceMetadata(BaseModel):
    """Tracks provenance, resolution, freshness, and reliability for every data point."""

    data_source: str = Field(..., description="Originating API, satellite mission, or statistical agency")
    source_url: Optional[str] = None
    acquisition_timestamp: Optional[datetime] = None
    spatial_resolution: str = Field(..., description="e.g., 10m, 250m, ~11km grid, district-level")
    geographic_scope: str = Field(..., description="field, point_grid, district, state, national")
    measurement_type: MeasurementType
    cloud_cover_pct: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    missing_ratio: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    evidence_quality_score: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    limitations: list[str] = Field(default_factory=list)


class DataSourceInfo(BaseModel):
    """Public metadata entry for a configured or optional external data provider."""

    key: str
    name: str
    category: str
    access_mode: Literal["keyless_public", "optional_credentials"]
    configured: bool
    license: str
    spatial_resolution: str
    temporal_resolution: str
    source_url: str
    intended_usage: str
    limitations: str


class HealthResponse(BaseModel):
    """Backend health and configuration readiness payload."""

    status: str
    app_name: str
    environment: str
    database_connected: bool
    optional_providers: dict[str, bool]
    timestamp_utc: datetime
    notes: list[str] = Field(default_factory=list)
    extra: dict[str, Any] = Field(default_factory=dict)
