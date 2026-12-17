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
