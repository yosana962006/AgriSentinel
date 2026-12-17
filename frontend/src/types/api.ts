export interface HealthResponse {
  status: string;
  app_name: string;
  environment: string;
  database_connected: boolean;
  optional_providers: Record<string, boolean>;
  timestamp_utc: string;
  notes: string[];
}

export interface DataSourceInfo {
  key: string;
  name: string;
  category: string;
  access_mode: 'keyless_public' | 'optional_credentials';
  configured: boolean;
  license: string;
  spatial_resolution: string;
  temporal_resolution: string;
  source_url: string;
  intended_usage: string;
  limitations: string;
}

export interface UserProfile {
  id: number;
  email: string;
  full_name: string;
  preferred_language: string;
  created_at: string;
}

export interface AuthTokenResponse {
  access_token: string;
  token_type: string;
  user: UserProfile;
}

export interface GeoJsonPolygon {
  type: 'Polygon' | 'MultiPolygon';
  coordinates: number[][][];
}

export interface SavedField {
  id: number;
  name: string;
  crop_type: string | null;
  season: string | null;
  sowing_date: string | null;
  state: string | null;
  district: string | null;
  geometry: GeoJsonPolygon;
  centroid_lat: number;
  centroid_lon: number;
  area_hectares: number;
  created_at: string;
}

export interface FieldCreatePayload {
  name: string;
  crop_type?: string | null;
  season?: string | null;
  sowing_date?: string | null;
  state?: string | null;
  district?: string | null;
  geometry: GeoJsonPolygon;
}

export interface GeoSearchResult {
  display_name: string;
  lat: number;
  lon: number;
  type: string | null;
  state: string | null;
  district: string | null;
  postcode: string | null;
}

export interface GeoSearchResponse {
  query: string;
  source: string;
  results: GeoSearchResult[];
}

export interface ReverseGeoResponse {
  source: string;
  display_name: string | null;
  locality: string | null;
  district: string | null;
  state: string | null;
  postcode: string | null;
}

export interface HazardAlert {
  identifier: string | null;
  disaster_type: string;
  severity: string;
  severity_level: string | null;
  severity_color: string | null;
  issuing_authority: string;
  area_description: string;
  warning_message: string;
  effective_start_time: string | null;
  effective_end_time: string | null;
  centroid_lat: number | null;
  centroid_lon: number | null;
  source_link: string;
  portal_url: string;
  distance_km?: number | null;
  match_reason?: string;
}

export interface IndiaHazardsResponse {
  source: string;
  portal_url: string;
  measurement_type: string;
  disclaimer: string;
  total_active_alerts: number;
  nearby_alerts: HazardAlert[];
  alerts: HazardAlert[];
}

export interface EvidenceInfo {
  data_source: string;
  source_url?: string;
  acquisition_timestamp?: string;
  spatial_resolution: string;
  geographic_scope?: string;
  measurement_type: string;
  limitations?: string[];
}

export interface DailyForecastPoint {
  date: string;
  temp_max_c: number | null;
  temp_min_c: number | null;
  precipitation_mm: number | null;
  precip_probability_pct: number | null;
  et0_mm: number | null;
  wind_max_kmh: number | null;
}

export interface LocationIntelligenceResponse {
  coordinates: { latitude: number; longitude: number };
  bbox: number[];
  generated_at_utc: string;
  field?: {
    id: number;
    name: string;
    crop_type: string | null;
    season: string | null;
    sowing_date: string | null;
    state: string | null;
    district: string | null;
    area_hectares: number;
    area_acres: number;
  };
  weather: {
    available: boolean;
    error?: string;
    current?: {
      temperature_2m?: number;
      relative_humidity_2m?: number;
      precipitation?: number;
      wind_speed_10m?: number;
      time?: string;
    };
    daily_forecast?: DailyForecastPoint[];
    seven_day_rain_mm?: number;
    seven_day_et0_mm?: number;
    evidence?: EvidenceInfo;
  };
  climate_history: {
    requested_range: { start_date: string; end_date: string };
    era5_archive: {
      available: boolean;
      error?: string;
      effective_range?: { start_date: string; end_date: string };
      summary?: {
        days_returned: number;
        mean_temp_c: number | null;
        total_precip_mm: number | null;
        total_et0_mm: number | null;
        daily_series: Array<{
          date: string;
          temp_mean_c: number | null;
          precip_mm: number | null;
          et0_mm: number | null;
        }>;
      };
      evidence?: EvidenceInfo;
    };
    nasa_power: {
      available: boolean;
      error?: string;
      effective_range?: { start_date: string; end_date: string };
      summary?: {
        days_observed: number;
        mean_temp_c: number | null;
        total_precip_mm: number | null;
        mean_solar_mj_m2_day: number | null;
        mean_rel_humidity_pct: number | null;
      };
      evidence?: EvidenceInfo;
    };
  };
  soil: {
    available: boolean;
    error?: string;
    summary?: {
      depth_interval: string;
      ph_h2o: number | null;
      soil_organic_carbon_g_kg: number | null;
      sand_pct: number | null;
      silt_pct: number | null;
      clay_pct: number | null;
      estimated_texture_class: string | null;
      npk_live_available: boolean;
    };
    evidence?: EvidenceInfo;
  };
  satellite_availability: {
    available: boolean;
    error?: string;
    scene_count?: number;
    scenes?: Array<{
      id: string;
      datetime: string | null;
      cloud_cover_pct: number | null;
      platform: string | null;
    }>;
    evidence?: EvidenceInfo;
  };
  hazards: {
    available: boolean;
    error?: string;
    total_india_alerts?: number;
    nearby_alert_count?: number;
    nearby_alerts?: HazardAlert[];
    evidence?: EvidenceInfo;
  };
}

export interface IndexSummaryStats {
  mean: number | null;
  median: number | null;
  std: number | null;
  min: number | null;
  max: number | null;
  p10: number | null;
  p90: number | null;
}

export interface SatelliteObservationQuality {
  evidence_quality_score: number;
  confidence_tier: 'high' | 'medium' | 'low' | 'unusable';
  usable_for_decision: boolean;
  valid_pixel_ratio: number;
  age_days: number | null;
  reasons: string[];
}

export interface SatelliteCropObservation {
  scene_id: string;
  acquisition_datetime: string | null;
  acquisition_date: string | null;
  platform: string;
  tile_cloud_cover_pct: number | null;
  total_polygon_pixels: number;
  valid_pixel_count: number;
  cloud_shadow_pixels: number;
  polygon_cloud_shadow_pct: number;
  quality: SatelliteObservationQuality;
  indices: {
    ndvi: IndexSummaryStats;
    ndwi: IndexSummaryStats;
    ndmi: IndexSummaryStats;
    ndre: IndexSummaryStats;
  };
  provenance: {
    data_source: string;
    spatial_resolution: string;
    measurement_type: string;
    scl_mask_applied: boolean;
    formulas: Record<string, string>;
  };
}

export interface CropHealthResponse {
  field: {
    id: number;
    name: string;
    crop_type: string | null;
    season: string | null;
    area_hectares: number;
  };
  date_range: { start_date: string; end_date: string };
  generated_at_utc: string;
  sync_stats: {
    synced: boolean;
    newly_extracted_scenes: number;
    total_scenes_in_window: number;
    extraction_errors: Array<{ scene_id: string; error: string }>;
  };
  latest_usable_observation: SatelliteCropObservation | null;
  trend_and_anomaly: {
    status: string;
    canopy_condition: string;
    usable_observation_count: number;
    total_observation_count: number;
    latest_usable_date: string | null;
    baseline_ndvi_mean: number | null;
    delta_ndvi: number | null;
    ndvi_slope_per_week: number | null;
    confidence: string;
    explanation: string;
    recommendations: string[];
  };
  observations: SatelliteCropObservation[];
  data_distinction: {
    field_analytics_source: string;
    visual_map_overlay_source: string;
    sar_fallback_status: string;
  };
}
