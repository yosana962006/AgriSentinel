import {
  Bar,
  CartesianGrid,
  ComposedChart,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { AlertTriangle, CloudRain, Droplets, Satellite, Sprout, Thermometer } from 'lucide-react';
import { EvidenceBadge } from '../components/EvidenceBadge';
import type { LocationIntelligenceResponse } from '../types/api';

interface FieldIntelligencePanelProps {
  intelligence: LocationIntelligenceResponse | null;
  loading: boolean;
  error: string | null;
}

export function FieldIntelligencePanel({
  intelligence,
  loading,
  error,
}: FieldIntelligencePanelProps) {
  if (loading) {
    return (
      <div className="rounded-xl border border-[#D8D5C9] bg-white p-6 text-sm text-[#55635A]">
        Retrieving live weather, historical climate, soil baseline, Sentinel-2 scene inventory, and NDMA SACHET hazard records...
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-xl border border-[#E2B4A8] bg-[#FDF2EF] p-4 text-sm text-[#8F2D19]">
        <strong>Unable to load field intelligence:</strong> {error}
      </div>
    );
  }

  if (!intelligence) return null;

  const { weather, climate_history, soil, satellite_availability, hazards, field } = intelligence;
  const current = weather.current ?? {};
  const forecast = weather.daily_forecast ?? [];
  const archiveSummary = climate_history.era5_archive.summary;
  const powerSummary = climate_history.nasa_power.summary;

  return (
    <div className="space-y-5">
      {field && (
        <div className="rounded-xl border border-[#CBE0D0] bg-[#F2F7F3] px-5 py-3.5 flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="flex items-center gap-2">
              <Sprout className="h-4 w-4 text-[#224C37]" />
              <h2 className="text-base font-semibold text-[#16221B]">{field.name}</h2>
            </div>
            <p className="text-xs text-[#445249] mt-0.5">
              {[field.crop_type, field.season, field.district, field.state].filter(Boolean).join(' · ') ||
                'Metadata not specified'}
            </p>
          </div>
          <div className="text-right text-xs">
            <div className="font-semibold text-[#16221B]">
              {field.area_hectares.toFixed(2)} ha ({field.area_acres.toFixed(2)} acres)
            </div>
            <div className="font-mono text-[#55635A]">
              {intelligence.coordinates.latitude.toFixed(5)},{' '}
              {intelligence.coordinates.longitude.toFixed(5)}
            </div>
          </div>
        </div>
      )}

      {/* Top KPI Cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-xl border border-[#D8D5C9] bg-white p-4">
          <div className="flex items-center justify-between text-xs text-[#55635A]">
            <span>Current Weather</span>
            <Thermometer className="h-4 w-4 text-[#224C37]" />
          </div>
          {weather.available ? (
            <>
              <p className="mt-2 text-2xl font-semibold">
                {current.temperature_2m ?? '—'} °C
              </p>
              <p className="mt-1 text-xs text-[#445249]">
                RH: {current.relative_humidity_2m ?? '—'}% · Wind: {current.wind_speed_10m ?? '—'} km/h
              </p>
              <EvidenceBadge evidence={weather.evidence} />
            </>
          ) : (
            <p className="mt-2 text-xs text-[#8F2D19]">Unavailable: {weather.error}</p>
          )}
        </div>

        <div className="rounded-xl border border-[#D8D5C9] bg-white p-4">
          <div className="flex items-center justify-between text-xs text-[#55635A]">
            <span>7-Day Rain vs ET₀</span>
            <CloudRain className="h-4 w-4 text-[#1E4B7A]" />
          </div>
          {weather.available ? (
            <>
              <p className="mt-2 text-2xl font-semibold">
                {weather.seven_day_rain_mm ?? 0} mm
              </p>
              <p className="mt-1 text-xs text-[#445249]">
                7-day FAO-56 ET₀ demand: {weather.seven_day_et0_mm ?? '—'} mm
              </p>
              <EvidenceBadge evidence={weather.evidence} />
            </>
          ) : (
            <p className="mt-2 text-xs text-[#8F2D19]">Unavailable</p>
          )}
        </div>

        <div className="rounded-xl border border-[#D8D5C9] bg-white p-4">
          <div className="flex items-center justify-between text-xs text-[#55635A]">
            <span>SoilGrids Topsoil (0–15 cm)</span>
            <Droplets className="h-4 w-4 text-[#8C6226]" />
          </div>
          {soil.available && soil.summary ? (
            <>
              <p className="mt-2 text-lg font-semibold">
                {soil.summary.estimated_texture_class ?? 'Texture N/A'} · pH{' '}
                {soil.summary.ph_h2o ?? '—'}
              </p>
              <p className="mt-1 text-xs text-[#445249]">
                SOC: {soil.summary.soil_organic_carbon_g_kg ?? '—'} g/kg · Clay:{' '}
                {soil.summary.clay_pct ?? '—'}%
              </p>
              <p className="mt-1 text-[11px] text-[#7D571D]">
                Static baseline only — live NPK not measured
              </p>
              <EvidenceBadge evidence={soil.evidence} />
            </>
          ) : (
            <p className="mt-2 text-xs text-[#8F2D19]">
              SoilGrids unavailable: {soil.error ?? 'Unknown error'}
            </p>
          )}
        </div>

        <div className="rounded-xl border border-[#D8D5C9] bg-white p-4">
          <div className="flex items-center justify-between text-xs text-[#55635A]">
            <span>Sentinel-2 L2A Availability</span>
            <Satellite className="h-4 w-4 text-[#224C37]" />
          </div>
          {satellite_availability.available ? (
            <>
              <p className="mt-2 text-2xl font-semibold">
                {satellite_availability.scene_count ?? 0} scenes
              </p>
              <p className="mt-1 text-xs text-[#445249]">
                Latest:{' '}
                {satellite_availability.scenes?.[0]?.datetime?.slice(0, 10) ?? 'None in window'} (
                {satellite_availability.scenes?.[0]?.cloud_cover_pct?.toFixed(1) ?? '—'}% cloud)
              </p>
              <EvidenceBadge evidence={satellite_availability.evidence} />
            </>
          ) : (
            <p className="mt-2 text-xs text-[#8F2D19]">
              Unavailable: {satellite_availability.error}
            </p>
          )}
        </div>
      </div>

      {/* Charts: 7-Day Forecast & Historical Climate */}
      <div className="grid gap-4 lg:grid-cols-2">
        <div className="rounded-xl border border-[#D8D5C9] bg-white p-4">
          <h3 className="text-sm font-semibold">7-Day Rainfall &amp; FAO-56 ET₀ Forecast</h3>
          <p className="text-xs text-[#55635A] mb-3">
            Daily precipitation (mm) vs. reference crop evapotranspiration (mm)
          </p>
          {forecast.length > 0 ? (
            <div className="h-56 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart data={forecast}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#ECE8DC" />
                  <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="precipitation_mm" name="Rain (mm)" fill="#2563EB" radius={[4, 4, 0, 0]} />
                  <Line
                    type="monotone"
                    dataKey="et0_mm"
                    name="ET0 (mm)"
                    stroke="#D97706"
                    strokeWidth={2}
                  />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <p className="text-xs text-[#55635A]">No forecast data available.</p>
          )}
        </div>

        <div className="rounded-xl border border-[#D8D5C9] bg-white p-4 space-y-3">
          <div>
            <h3 className="text-sm font-semibold">
              Historical Climate Summary ({climate_history.requested_range.start_date} →{' '}
              {climate_history.requested_range.end_date})
            </h3>
            <p className="text-xs text-[#55635A]">
              Cross-referenced from Open-Meteo ERA5 Archive (~9–25 km) &amp; NASA POWER (~50 km)
            </p>
          </div>

          <div className="grid grid-cols-2 gap-3 text-xs">
            <div className="rounded-lg bg-[#FAF9F5] border border-[#E7E4DA] p-3">
              <div className="font-medium text-[#55635A]">ERA5 Archive</div>
              {archiveSummary ? (
                <div className="mt-1 space-y-0.5 text-[#1A241E]">
                  <div>Mean Temp: {archiveSummary.mean_temp_c ?? '—'} °C</div>
                  <div>Total Rain: {archiveSummary.total_precip_mm ?? '—'} mm</div>
                  <div>Total ET₀: {archiveSummary.total_et0_mm ?? '—'} mm</div>
                </div>
              ) : (
                <div className="mt-1 text-[#8F2D19]">Unavailable</div>
              )}
            </div>

            <div className="rounded-lg bg-[#FAF9F5] border border-[#E7E4DA] p-3">
              <div className="font-medium text-[#55635A]">NASA POWER (AG)</div>
              {powerSummary ? (
                <div className="mt-1 space-y-0.5 text-[#1A241E]">
                  <div>Mean Temp: {powerSummary.mean_temp_c ?? '—'} °C</div>
                  <div>Total Rain: {powerSummary.total_precip_mm ?? '—'} mm</div>
                  <div>Solar: {powerSummary.mean_solar_mj_m2_day ?? '—'} MJ/m²/d</div>
                </div>
              ) : (
                <div className="mt-1 text-[#8F2D19]">Unavailable</div>
              )}
            </div>
          </div>

          {archiveSummary && archiveSummary.daily_series.length > 0 && (
            <div className="h-36 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart data={archiveSummary.daily_series}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#ECE8DC" />
                  <XAxis dataKey="date" tick={{ fontSize: 10 }} />
                  <YAxis tick={{ fontSize: 10 }} />
                  <Tooltip />
                  <Bar dataKey="precip_mm" name="Historical Rain (mm)" fill="#3B82F6" />
                  <Line
                    type="monotone"
                    dataKey="temp_mean_c"
                    name="Mean Temp (°C)"
                    stroke="#15803D"
                    dot={false}
                  />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>

      {/* Official Natural Hazards & Satellite Scene Table */}
      <div className="grid gap-4 lg:grid-cols-2">
        <div className="rounded-xl border border-[#D8D5C9] bg-white p-4 space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <AlertTriangle className="h-4 w-4 text-[#B45309]" />
              <h3 className="text-sm font-semibold">Official Natural Hazard Alerts (NDMA SACHET)</h3>
            </div>
            <span className="text-xs text-[#55635A]">
              {hazards.nearby_alert_count ?? 0} nearby · {hazards.total_india_alerts ?? 0} active in India
            </span>
          </div>

          {hazards.available ? (
            hazards.nearby_alerts && hazards.nearby_alerts.length > 0 ? (
              <div className="space-y-2">
                {hazards.nearby_alerts.map((alert, idx) => (
                  <div
                    key={`${alert.identifier ?? idx}`}
                    className="rounded-lg border border-[#EBC0B8] bg-[#FDF4F2] p-3 text-xs space-y-1"
                  >
                    <div className="flex items-center justify-between font-semibold text-[#942919]">
                      <span>
                        {alert.disaster_type} ({alert.severity})
                      </span>
                      {alert.distance_km !== undefined && alert.distance_km !== null && (
                        <span className="font-mono">{alert.distance_km} km away</span>
                      )}
                    </div>
                    <p className="text-[#2A382F]">{alert.warning_message}</p>
                    <p className="text-[#55635A]">
                      <strong>Issuer:</strong> {alert.issuing_authority} ·{' '}
                      <strong>Valid:</strong> {alert.effective_start_time} →{' '}
                      {alert.effective_end_time}
                    </p>
                    <a
                      href={alert.source_link}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-block font-medium text-[#224C37] underline"
                    >
                      View official CAP alert
                    </a>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-xs text-[#445249]">
                No active NDMA SACHET alerts matched within 175 km or district/state text for this location.
              </p>
            )
          ) : (
            <p className="text-xs text-[#8F2D19]">NDMA SACHET unavailable: {hazards.error}</p>
          )}
          <EvidenceBadge evidence={hazards.evidence} />
        </div>

        <div className="rounded-xl border border-[#D8D5C9] bg-white p-4 space-y-3">
          <h3 className="text-sm font-semibold">Available Sentinel-2 L2A Satellite Acquisitions</h3>
          {satellite_availability.available &&
          satellite_availability.scenes &&
          satellite_availability.scenes.length > 0 ? (
            <div className="max-h-52 overflow-y-auto divide-y divide-[#EFECE2] text-xs">
              {satellite_availability.scenes.map((scene) => (
                <div key={scene.id} className="py-2 flex items-center justify-between gap-2">
                  <div>
                    <div className="font-mono font-medium text-[#1A241E]">{scene.id}</div>
                    <div className="text-[#55635A]">
                      {scene.datetime?.replace('T', ' ').slice(0, 19)} UTC · {scene.platform}
                    </div>
                  </div>
                  <span
                    className={`rounded px-2 py-0.5 font-mono ${
                      (scene.cloud_cover_pct ?? 100) <= 20
                        ? 'bg-[#E5F2EA] text-[#1D5B39]'
                        : 'bg-[#F5EFE2] text-[#7D571D]'
                    }`}
                  >
                    {scene.cloud_cover_pct !== null
                      ? `${scene.cloud_cover_pct.toFixed(1)}% cloud`
                      : 'Cloud N/A'}
                  </span>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-xs text-[#55635A]">
              No Sentinel-2 L2A scenes (&le; 60% cloud cover) found in the selected date window.
            </p>
          )}
        </div>
      </div>
    </div>
  );
}
