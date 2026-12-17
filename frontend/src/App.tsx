import { useEffect, useState } from 'react';
import {
  Activity,
  CloudSun,
  Database,
  Layers,
  MapPin,
  ShieldCheck,
  Sprout,
} from 'lucide-react';
import { FieldPreviewMap } from './maps/FieldPreviewMap';
import { fetchDataSources, fetchSystemHealth } from './services/api';
import type { DataSourceInfo, HealthResponse } from './types/api';

type ActiveTab = 'overview' | 'map' | 'sources';

export default function App() {
  const [tab, setTab] = useState<ActiveTab>('overview');
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [sources, setSources] = useState<DataSourceInfo[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    Promise.all([fetchSystemHealth(), fetchDataSources()])
      .then(([h, s]) => {
        if (!active) return;
        setHealth(h);
        setSources(s);
      })
      .catch((err: unknown) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : 'Unable to reach AgriSentinel API.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const keylessCount = sources.filter((s) => s.access_mode === 'keyless_public').length;
  const optionalConfiguredCount = sources.filter(
    (s) => s.access_mode === 'optional_credentials' && s.configured,
  ).length;

  return (
    <div className="min-h-screen flex flex-col bg-[#F6F5F0] text-[#1A241E]">
      <header className="border-b border-[#DCD8CB] bg-white">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-5 py-3.5">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#224C37] text-white">
              <Sprout className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-base font-bold tracking-tight text-[#16221B]">AgriSentinel</h1>
              <p className="text-xs text-[#55635A]">
                Evidence-Aware Agricultural Intelligence &amp; Decision Support
              </p>
            </div>
          </div>

          <nav className="flex items-center gap-1.5 text-sm">
            {[
              { id: 'overview', label: 'Platform Status', icon: Activity },
              { id: 'map', label: 'Agricultural Map', icon: MapPin },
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
        </div>
      </header>

      <main className="mx-auto w-full max-w-7xl flex-1 px-5 py-6 space-y-6">
        {error && (
          <div className="rounded-xl border border-[#E2B4A8] bg-[#FDF2EF] px-4 py-3 text-sm text-[#8F2D19]">
            <strong>Backend connection notice:</strong> {error}. Start the FastAPI server with{' '}
            <code className="font-mono text-xs">uvicorn backend.app.main:app --reload</code> to load live provider checks.
          </div>
        )}

        {tab === 'overview' && (
          <>
            <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <div className="rounded-xl border border-[#D8D5C9] bg-white p-4">
                <div className="flex items-center justify-between text-xs font-medium text-[#55635A]">
                  <span>Backend API</span>
                  <ShieldCheck className="h-4 w-4 text-[#224C37]" />
                </div>
                <p className="mt-2 text-xl font-semibold">
                  {loading ? 'Checking…' : health ? health.status.toUpperCase() : 'Offline'}
                </p>
                <p className="mt-1 text-xs text-[#55635A]">
                  Database: {health?.database_connected ? 'Connected' : 'Not connected'}
                </p>
              </div>

              <div className="rounded-xl border border-[#D8D5C9] bg-white p-4">
                <div className="flex items-center justify-between text-xs font-medium text-[#55635A]">
                  <span>Keyless Public Sources</span>
                  <CloudSun className="h-4 w-4 text-[#224C37]" />
                </div>
                <p className="mt-2 text-xl font-semibold">{keylessCount}</p>
                <p className="mt-1 text-xs text-[#55635A]">
                  Open-Meteo, NASA POWER, Sentinel-2, SoilGrids, SACHET, Nominatim, FAOSTAT
                </p>
              </div>

              <div className="rounded-xl border border-[#D8D5C9] bg-white p-4">
                <div className="flex items-center justify-between text-xs font-medium text-[#55635A]">
                  <span>Optional Provider Keys</span>
                  <Layers className="h-4 w-4 text-[#8C6226]" />
                </div>
                <p className="mt-2 text-xl font-semibold">{optionalConfiguredCount} / 3</p>
                <p className="mt-1 text-xs text-[#55635A]">
                  Data.gov.in, Copernicus CDSE, Bhashini (modular via .env)
                </p>
              </div>

              <div className="rounded-xl border border-[#D8D5C9] bg-white p-4">
                <div className="flex items-center justify-between text-xs font-medium text-[#55635A]">
                  <span>Build Milestone</span>
                  <MapPin className="h-4 w-4 text-[#224C37]" />
                </div>
                <p className="mt-2 text-xl font-semibold">Phase 1 &amp; 2</p>
                <p className="mt-1 text-xs text-[#55635A]">
                  Foundation, auth, field geometry &amp; data discovery ready
                </p>
              </div>
            </section>

            <FieldPreviewMap />
          </>
        )}

        {tab === 'map' && <FieldPreviewMap />}

        {tab === 'sources' && (
          <section className="rounded-xl border border-[#D8D5C9] bg-white overflow-hidden">
            <div className="border-b border-[#E7E4DA] px-5 py-4 bg-[#FAF9F5]">
              <h2 className="text-base font-semibold">Registered External Datasets &amp; APIs</h2>
              <p className="text-xs text-[#55635A] mt-0.5">
                Every external source declares its spatial resolution, license, credentials requirement, and known limitations.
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
                    <strong>Limitations:</strong> {src.limitations} · <strong>License:</strong> {src.license}
                  </p>
                </div>
              ))}
              {sources.length === 0 && !loading && (
                <p className="p-5 text-sm text-[#55635A]">
                  No sources loaded yet. Ensure the FastAPI backend is running on port 8000.
                </p>
              )}
            </div>
          </section>
        )}
      </main>
    </div>
  );
}
