import type { DataSourceInfo, HealthResponse } from '../types/api';

const API_BASE = '/api/v1';

async function fetchJson<T>(path: string): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`);
  if (!response.ok) {
    throw new Error(`API error (${response.status}): ${response.statusText}`);
  }
  return (await response.json()) as T;
}

export function fetchSystemHealth(): Promise<HealthResponse> {
  return fetchJson<HealthResponse>('/health');
}

export function fetchDataSources(): Promise<DataSourceInfo[]> {
  return fetchJson<DataSourceInfo[]>('/sources');
}
