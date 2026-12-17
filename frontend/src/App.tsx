import { useCallback, useEffect, useState } from 'react';
import {
  AlertTriangle,
  Database,
  LogIn,
  LogOut,
  MapPin,
  Satellite,
  Sprout,
  Tractor,
  User as UserIcon,
} from 'lucide-react';
import { AuthPanel } from './components/AuthPanel';
import { CropHealthPanel } from './dashboards/CropHealthPanel';
import { FieldIntelligencePanel } from './dashboards/FieldIntelligencePanel';
import { AgriculturalMap } from './maps/AgriculturalMap';
import {
  createSavedField,
  deleteSavedField,
  fetchDataSources,
  fetchFieldCropHealth,
  fetchFieldIntelligence,
  fetchIndiaHazards,
  fetchMe,
  fetchPointIntelligence,
  fetchSavedFields,
} from './services/api';
import type {
  AuthTokenResponse,
  CropHealthResponse,
  DataSourceInfo,
  FieldCreatePayload,
  HazardAlert,
  LocationIntelligenceResponse,
  SavedField,
  UserProfile,
} from './types/api';

type ActiveTab = 'map' | 'crop-health' | 'fields' | 'hazards' | 'sources';

const TOKEN_STORAGE_KEY = 'agrisentinel_token';

function defaultDates(): { start: string; end: string } {
  const end = new Date();
  const start = new Date(end.getTime() - 30 * 86400 * 1000);
  return {
    start: start.toISOString().slice(0, 10),
    end: end.toISOString().slice(0, 10),
  };
}

export default function App() {
  const initialDates = defaultDates();
  const [tab, setTab] = useState<ActiveTab>('map');
  const [token, setToken] = useState<string | null>(() => localStorage.getItem(TOKEN_STORAGE_KEY));
  const [user, setUser] = useState<UserProfile | null>(null);
  const [showAuthModal, setShowAuthModal] = useState(false);

  const [savedFields, setSavedFields] = useState<SavedField[]>([]);
  const [selectedFieldId, setSelectedFieldId] = useState<number | null>(null);
  const [activePoint, setActivePoint] = useState<{
    lat: number;
    lon: number;
    label: string;
    state?: string | null;
    district?: string | null;
  }>({
    lat: 11.0168,
    lon: 76.9558,
    label: 'Coimbatore Reference Region',
    state: 'Tamil Nadu',
    district: 'Coimbatore',
  });

  const [startDate, setStartDate] = useState(initialDates.start);
  const [endDate, setEndDate] = useState(initialDates.end);

  const [intelligence, setIntelligence] = useState<LocationIntelligenceResponse | null>(null);
  const [intelLoading, setIntelLoading] = useState(false);
  const [intelError, setIntelError] = useState<string | null>(null);

  const [cropHealth, setCropHealth] = useState<CropHealthResponse | null>(null);
  const [cropHealthLoading, setCropHealthLoading] = useState(false);
  const [cropHealthError, setCropHealthError] = useState<string | null>(null);
  const [cropHealthStart, setCropHealthStart] = useState(() => {
    const d = new Date(Date.now() - 60 * 86400 * 1000);
    return d.toISOString().slice(0, 10);
  });
  const [cropHealthEnd, setCropHealthEnd] = useState(() => new Date().toISOString().slice(0, 10));

  const [indiaHazards, setIndiaHazards] = useState<HazardAlert[]>([]);
  const [sources, setSources] = useState<DataSourceInfo[]>([]);

  // Restore session & saved fields if token exists
  useEffect(() => {
    fetchDataSources()
      .then(setSources)
      .catch(() => undefined);

    fetchIndiaHazards()
      .then((res) => setIndiaHazards(res.alerts))
      .catch(() => undefined);
  }, []);

  useEffect(() => {
    if (!token) {
      setUser(null);
      setSavedFields([]);
      setSelectedFieldId(null);
      return;
    }

    let active = true;
    Promise.all([fetchMe(token), fetchSavedFields(token)])
      .then(([profile, fields]) => {
        if (!active) return;
        setUser(profile);
        setSavedFields(fields);
        if (fields.length > 0) {
          setSelectedFieldId(fields[0].id);
          setActivePoint({
            lat: fields[0].centroid_lat,
            lon: fields[0].centroid_lon,
            label: fields[0].name,
            state: fields[0].state,
            district: fields[0].district,
          });
        }
      })
      .catch(() => {
        if (!active) return;
        localStorage.removeItem(TOKEN_STORAGE_KEY);
        setToken(null);
        setUser(null);
      });

    return () => {
      active = false;
    };
  }, [token]);

  // Load intelligence whenever selected field, active map point, or date range changes
  useEffect(() => {
    let active = true;
    setIntelLoading(true);
    setIntelError(null);

    const req =
      selectedFieldId && token
        ? fetchFieldIntelligence(token, selectedFieldId, startDate, endDate)
        : fetchPointIntelligence({
            lat: activePoint.lat,
            lon: activePoint.lon,
            startDate,
            endDate,
            state: activePoint.state,
            district: activePoint.district,
          });

    req
      .then((res) => {
        if (active) setIntelligence(res);
      })
      .catch((err: unknown) => {
        if (active) {
          setIntelError(err instanceof Error ? err.message : 'Intelligence request failed.');
        }
      })
      .finally(() => {
        if (active) setIntelLoading(false);
      });

    return () => {
      active = false;
    };
  }, [selectedFieldId, token, activePoint, startDate, endDate]);

  const loadCropHealth = useCallback(
    (sync = true) => {
      if (!selectedFieldId || !token) {
        setCropHealth(null);
        return;
      }
      setCropHealthLoading(true);
      setCropHealthError(null);
      fetchFieldCropHealth(token, selectedFieldId, cropHealthStart, cropHealthEnd, sync)
        .then(setCropHealth)
        .catch((err: unknown) => {
          setCropHealthError(
            err instanceof Error ? err.message : 'Unable to fetch Sentinel-2 crop health.',
          );
        })
        .finally(() => setCropHealthLoading(false));
    },
    [selectedFieldId, token, cropHealthStart, cropHealthEnd],
  );

  useEffect(() => {
    if (tab === 'crop-health' && selectedFieldId && token) {
      loadCropHealth(true);
    }
  }, [tab, selectedFieldId, token, cropHealthStart, cropHealthEnd, loadCropHealth]);

  const handleAuthenticated = useCallback((auth: AuthTokenResponse) => {
    localStorage.setItem(TOKEN_STORAGE_KEY, auth.access_token);
    setToken(auth.access_token);
    setUser(auth.user);
  }, []);

  function handleLogout() {
    localStorage.removeItem(TOKEN_STORAGE_KEY);
    setToken(null);
    setUser(null);
    setSavedFields([]);
    setSelectedFieldId(null);
  }

  async function handleSaveField(payload: FieldCreatePayload) {
    if (!token) {
      setShowAuthModal(true);
      return;
    }
    const created = await createSavedField(token, payload);
    setSavedFields((prev) => [created, ...prev]);
    setSelectedFieldId(created.id);
    setActivePoint({
      lat: created.centroid_lat,
      lon: created.centroid_lon,
      label: created.name,
      state: created.state,
      district: created.district,
    });
  }

  async function handleDeleteField(fieldId: number) {
    if (!token) return;
    await deleteSavedField(token, fieldId);
    setSavedFields((prev) => prev.filter((f) => f.id !== fieldId));
    if (selectedFieldId === fieldId) {
      setSelectedFieldId(null);
    }
  }

  return (
    <div className="min-h-screen flex flex-col bg-[#F6F5F0] text-[#1A241E]">
      <header className="border-b border-[#DCD8CB] bg-white">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-5 py-3">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#224C37] text-white">
              <Sprout className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-base font-bold tracking-tight text-[#16221B]">AgriSentinel</h1>
              <p className="text-xs text-[#55635A]">
                Satellite-Driven Agricultural Intelligence &amp; Decision Support
              </p>
            </div>
          </div>

          <nav className="flex flex-wrap items-center gap-1.5 text-sm">
            {[
              { id: 'map', label: 'Agricultural Map', icon: MapPin },
              { id: 'crop-health', label: 'Crop Health', icon: Satellite },
              { id: 'fields', label: `My Fields (${savedFields.length})`, icon: Tractor },
              { id: 'hazards', label: `Hazards (${indiaHazards.length})`, icon: AlertTriangle },
              { id: 'sources', label: 'Data Sources', icon: Database },
            ].map(({ id, label, icon: Icon }) => (
              <button
                key={id}
                type="button"
                onClick={() => setTab(id as ActiveTab)}
                className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 font-medium transition-colors ${
                  tab === id
                    ? 'bg-[#224C37] text-white'
                    : 'text-[#3C4A41] hover:bg-[#EFECE2]'
                }`}
              >
                <Icon className="h-4 w-4" />
                {label}
              </button>
            ))}
          </nav>

          <div className="flex items-center gap-2 text-xs">
            {user ? (
              <div className="flex items-center gap-2">
                <span className="inline-flex items-center gap-1.5 rounded-lg bg-[#F2F0E8] px-2.5 py-1.5 font-medium text-[#1A241E]">
                  <UserIcon className="h-3.5 w-3.5 text-[#224C37]" />
                  {user.full_name}
                </span>
                <button
                  type="button"
                  onClick={handleLogout}
                  className="inline-flex items-center gap-1 rounded-lg border border-[#D0CCC0] px-2.5 py-1.5 text-[#445249] hover:bg-[#F4F2EC]"
                >
                  <LogOut className="h-3.5 w-3.5" />
                  Sign Out
                </button>
              </div>
            ) : (
              <button
                type="button"
                onClick={() => setShowAuthModal(true)}
                className="inline-flex items-center gap-1.5 rounded-lg bg-[#224C37] px-3 py-1.5 font-medium text-white hover:bg-[#193A29]"
              >
                <LogIn className="h-3.5 w-3.5" />
                Sign In / Save Fields
              </button>
            )}
          </div>
        </div>
      </header>

      <main className="mx-auto w-full max-w-7xl flex-1 px-5 py-6 space-y-6">
        {tab === 'map' && (
          <>
            {savedFields.length > 0 && (
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-xs font-medium text-[#55635A]">Saved Fields:</span>
                {savedFields.map((field) => (
                  <button
                    key={field.id}
                    type="button"
                    onClick={() => {
                      setSelectedFieldId(field.id);
                      setActivePoint({
                        lat: field.centroid_lat,
                        lon: field.centroid_lon,
                        label: field.name,
                        state: field.state,
                        district: field.district,
                      });
                    }}
                    className={`rounded-full border px-3 py-1 text-xs font-medium transition-colors ${
                      selectedFieldId === field.id
                        ? 'border-[#224C37] bg-[#224C37] text-white'
                        : 'border-[#D8D5C9] bg-white text-[#2A382F] hover:bg-[#F2F0E8]'
                    }`}
                  >
                    {field.name} · {field.area_hectares.toFixed(2)} ha
                  </button>
                ))}
              </div>
            )}

            <AgriculturalMap
              savedFields={savedFields}
              selectedFieldId={selectedFieldId}
              activePoint={activePoint}
              hazards={indiaHazards}
              isAuthenticated={Boolean(token)}
              startDate={startDate}
              endDate={endDate}
              onDateRangeChange={(s, e) => {
                setStartDate(s);
                setEndDate(e);
              }}
              onSelectPoint={(lat, lon, label) => {
                setSelectedFieldId(null);
                setActivePoint({ lat, lon, label });
              }}
              onSelectField={(field) => {
                setSelectedFieldId(field.id);
                setActivePoint({
                  lat: field.centroid_lat,
                  lon: field.centroid_lon,
                  label: field.name,
                  state: field.state,
                  district: field.district,
                });
              }}
              onSaveField={handleSaveField}
              onRequireAuth={() => setShowAuthModal(true)}
            />

            <FieldIntelligencePanel
              intelligence={intelligence}
              loading={intelLoading}
              error={intelError}
            />
          </>
        )}

        {tab === 'crop-health' && (
          <CropHealthPanel
            selectedField={savedFields.find((f) => f.id === selectedFieldId) ?? null}
            cropHealth={cropHealth}
            loading={cropHealthLoading}
            error={cropHealthError}
            startDate={cropHealthStart}
            endDate={cropHealthEnd}
            onDateRangeChange={(s, e) => {
              setCropHealthStart(s);
              setCropHealthEnd(e);
            }}
            onRefreshSync={() => loadCropHealth(true)}
            onRequireAuth={() => setShowAuthModal(true)}
            isAuthenticated={Boolean(token)}
          />
        )}

        {tab === 'fields' && (
          <section className="rounded-xl border border-[#D8D5C9] bg-white overflow-hidden">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#E7E4DA] bg-[#FAF9F5] px-5 py-4">
              <div>
                <h2 className="text-base font-semibold">My Agricultural Fields</h2>
                <p className="text-xs text-[#55635A]">
                  Geodesic boundaries and crop metadata stored privately for your account.
                </p>
              </div>
              {!user && (
                <button
                  type="button"
                  onClick={() => setShowAuthModal(true)}
                  className="rounded-lg bg-[#224C37] px-3 py-1.5 text-xs font-medium text-white"
                >
                  Sign In to Manage Fields
                </button>
              )}
            </div>

            {savedFields.length === 0 ? (
              <div className="p-6 text-sm text-[#55635A]">
                {user
                  ? 'No fields saved yet. Open the Agricultural Map tab and click "Draw Field Boundary" to outline your first parcel.'
                  : 'Sign in to save multiple farmland polygons and track historical intelligence per field.'}
              </div>
            ) : (
              <div className="divide-y divide-[#EDEAE0]">
                {savedFields.map((field) => (
                  <div
                    key={field.id}
                    className="flex flex-wrap items-center justify-between gap-4 px-5 py-4"
                  >
                    <div>
                      <h3 className="text-sm font-semibold">{field.name}</h3>
                      <p className="text-xs text-[#55635A] mt-0.5">
                        {[field.crop_type, field.season, field.district, field.state]
                          .filter(Boolean)
                          .join(' · ') || 'No crop/location tags'}
                      </p>
                      <p className="font-mono text-[11px] text-[#647369] mt-1">
                        Centroid: {field.centroid_lat.toFixed(5)}, {field.centroid_lon.toFixed(5)} ·
                        Area: {field.area_hectares.toFixed(2)} ha (
                        {(field.area_hectares * 2.47105).toFixed(2)} acres)
                      </p>
                    </div>
                    <div className="flex items-center gap-2 text-xs">
                      <button
                        type="button"
                        onClick={() => {
                          setSelectedFieldId(field.id);
                          setActivePoint({
                            lat: field.centroid_lat,
                            lon: field.centroid_lon,
                            label: field.name,
                            state: field.state,
                            district: field.district,
                          });
                          setTab('map');
                        }}
                        className="rounded-lg bg-[#224C37] px-3 py-1.5 font-medium text-white hover:bg-[#193A29]"
                      >
                        Inspect Intelligence
                      </button>
                      <button
                        type="button"
                        onClick={() => handleDeleteField(field.id)}
                        className="rounded-lg border border-[#E2B4A8] px-3 py-1.5 font-medium text-[#8F2D19] hover:bg-[#FDF2EF]"
                      >
                        Delete
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>
        )}

        {tab === 'hazards' && (
          <section className="rounded-xl border border-[#D8D5C9] bg-white overflow-hidden">
            <div className="border-b border-[#E7E4DA] bg-[#FAF9F5] px-5 py-4">
              <h2 className="text-base font-semibold">
                Official Natural Hazard Alerts — NDMA SACHET (India)
              </h2>
              <p className="text-xs text-[#55635A] mt-0.5">
                Live official CAP warnings from IMD, CWC, and State Disaster Management Authorities. AgriSentinel does not generate independent disaster predictions.
              </p>
            </div>
            <div className="divide-y divide-[#EDEAE0]">
              {indiaHazards.map((alert, idx) => (
                <div key={`${alert.identifier ?? idx}`} className="p-5 space-y-1.5 text-xs">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-sm font-semibold text-[#942919]">
                      {alert.disaster_type} — {alert.severity}
                    </span>
                    <span className="rounded bg-[#F2F0E8] px-2 py-0.5 text-[#445249]">
                      Issuer: {alert.issuing_authority}
                    </span>
                  </div>
                  <p className="text-sm text-[#1A241E]">{alert.warning_message}</p>
                  <p className="text-[#55635A]">
                    <strong>Affected Area:</strong> {alert.area_description}
                  </p>
                  <p className="text-[#55635A]">
                    <strong>Validity:</strong> {alert.effective_start_time} →{' '}
                    {alert.effective_end_time} ·{' '}
                    <a
                      href={alert.source_link}
                      target="_blank"
                      rel="noreferrer"
                      className="font-medium text-[#224C37] underline"
                    >
                      Official CAP XML
                    </a>
                  </p>
                </div>
              ))}
              {indiaHazards.length === 0 && (
                <p className="p-5 text-sm text-[#55635A]">
                  No active NDMA SACHET alerts retrieved or backend offline.
                </p>
              )}
            </div>
          </section>
        )}

        {tab === 'sources' && (
          <section className="rounded-xl border border-[#D8D5C9] bg-white overflow-hidden">
            <div className="border-b border-[#E7E4DA] px-5 py-4 bg-[#FAF9F5]">
              <h2 className="text-base font-semibold">Registered External Datasets &amp; APIs</h2>
              <p className="text-xs text-[#55635A] mt-0.5">
                Spatial resolution, license, credentials status, and scientific limitations for every source.
              </p>
            </div>
            <div className="divide-y divide-[#EDEAE0]">
              {sources.map((src) => (
                <div key={src.key} className="p-5 flex flex-col gap-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <h3 className="text-sm font-semibold">{src.name}</h3>
                      <span className="text-xs text-[#55635A]">{src.category}</span>
                    </div>
                    <div className="flex items-center gap-2 text-xs">
                      <span
                        className={`rounded-full px-2.5 py-0.5 font-medium ${
                          src.configured
                            ? 'bg-[#E5F2EA] text-[#1D5B39]'
                            : 'bg-[#F5EFE2] text-[#7D571D]'
                        }`}
                      >
                        {src.access_mode === 'keyless_public'
                          ? 'Keyless Public'
                          : src.configured
                            ? 'Credentials Configured'
                            : 'Optional Credentials Pending'}
                      </span>
                      <span className="font-mono text-[#445249] bg-[#F2F0E8] px-2 py-0.5 rounded">
                        {src.spatial_resolution}
                      </span>
                    </div>
                  </div>
                  <p className="text-xs text-[#2D3B33]">{src.intended_usage}</p>
                  <p className="text-xs text-[#6B5A45]">
                    <strong>Limitations:</strong> {src.limitations} · <strong>License:</strong>{' '}
                    {src.license}
                  </p>
                </div>
              ))}
            </div>
          </section>
        )}
      </main>

      {showAuthModal && (
        <AuthPanel onClose={() => setShowAuthModal(false)} onAuthenticated={handleAuthenticated} />
      )}
    </div>
  );
}
