import type {
  AuthTokenResponse,
  CropHealthResponse,
  DataSourceInfo,
  FieldCreatePayload,
  GeoSearchResponse,
  HealthResponse,
  IndiaHazardsResponse,
  LocationIntelligenceResponse,
  ReverseGeoResponse,
  SavedField,
  UserProfile,
} from '../types/api';

const API_BASE = '/api/v1';

async function requestJson<T>(
  path: string,
  options: RequestInit = {},
  token?: string | null,
): Promise<T> {
  const headers = new Headers(options.headers);
  if (!headers.has('Content-Type') && options.body) {
    headers.set('Content-Type', 'application/json');
  }
  if (token) {
    headers.set('Authorization', `Bearer ${token}`);
  }

  const response = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (!response.ok) {
    let detail = response.statusText;
    try {
      const body = (await response.json()) as { detail?: string };
      if (body.detail) detail = body.detail;
    } catch {
      // keep statusText
    }
    throw new Error(`API error (${response.status}): ${detail}`);
  }

  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

export function fetchSystemHealth(): Promise<HealthResponse> {
  return requestJson<HealthResponse>('/health');
}

export function fetchDataSources(): Promise<DataSourceInfo[]> {
  return requestJson<DataSourceInfo[]>('/sources');
}

export function registerAccount(payload: {
  email: string;
  full_name: string;
  preferred_language: string;
  password: string;
}): Promise<AuthTokenResponse> {
  return requestJson<AuthTokenResponse>('/auth/register', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function loginAccount(payload: {
  email: string;
  password: string;
}): Promise<AuthTokenResponse> {
  return requestJson<AuthTokenResponse>('/auth/login', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function fetchMe(token: string): Promise<UserProfile> {
  return requestJson<UserProfile>('/auth/me', {}, token);
}

export function fetchSavedFields(token: string): Promise<SavedField[]> {
  return requestJson<SavedField[]>('/fields', {}, token);
}

export function createSavedField(
  token: string,
  payload: FieldCreatePayload,
): Promise<SavedField> {
  return requestJson<SavedField>(
    '/fields',
    { method: 'POST', body: JSON.stringify(payload) },
    token,
  );
}

export function deleteSavedField(token: string, fieldId: number): Promise<void> {
  return requestJson<void>(`/fields/${fieldId}`, { method: 'DELETE' }, token);
}

export function searchLocation(query: string): Promise<GeoSearchResponse> {
  return requestJson<GeoSearchResponse>(`/geo/search?q=${encodeURIComponent(query)}`);
}

export function reverseGeocodePoint(lat: number, lon: number): Promise<ReverseGeoResponse> {
  return requestJson<ReverseGeoResponse>(`/geo/reverse?lat=${lat}&lon=${lon}`);
}

export function fetchIndiaHazards(params?: {
  lat?: number;
  lon?: number;
  state?: string | null;
  district?: string | null;
}): Promise<IndiaHazardsResponse> {
  const qs = new URLSearchParams();
  if (params?.lat !== undefined) qs.set('lat', String(params.lat));
  if (params?.lon !== undefined) qs.set('lon', String(params.lon));
  if (params?.state) qs.set('state', params.state);
  if (params?.district) qs.set('district', params.district);
  const query = qs.toString();
  return requestJson<IndiaHazardsResponse>(`/hazards/india${query ? `?${query}` : ''}`);
}

export function fetchPointIntelligence(params: {
  lat: number;
  lon: number;
  startDate: string;
  endDate: string;
  state?: string | null;
  district?: string | null;
}): Promise<LocationIntelligenceResponse> {
  const qs = new URLSearchParams({
    lat: String(params.lat),
    lon: String(params.lon),
    start_date: params.startDate,
    end_date: params.endDate,
  });
  if (params.state) qs.set('state', params.state);
  if (params.district) qs.set('district', params.district);
  return requestJson<LocationIntelligenceResponse>(`/intelligence/point?${qs.toString()}`);
}

export function fetchFieldIntelligence(
  token: string,
  fieldId: number,
  startDate: string,
  endDate: string,
): Promise<LocationIntelligenceResponse> {
  const qs = new URLSearchParams({ start_date: startDate, end_date: endDate });
  return requestJson<LocationIntelligenceResponse>(
    `/fields/${fieldId}/intelligence?${qs.toString()}`,
    {},
    token,
  );
}

export function fetchFieldCropHealth(
  token: string,
  fieldId: number,
  startDate: string,
  endDate: string,
  sync = true,
): Promise<CropHealthResponse> {
  const qs = new URLSearchParams({
    start_date: startDate,
    end_date: endDate,
    sync: String(sync),
  });
  return requestJson<CropHealthResponse>(
    `/fields/${fieldId}/crop-health?${qs.toString()}`,
    {},
    token,
  );
}
