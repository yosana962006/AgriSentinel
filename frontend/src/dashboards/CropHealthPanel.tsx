import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Activity, Info, RefreshCw, Satellite, ShieldAlert } from 'lucide-react';
import type { CropHealthResponse, SavedField } from '../types/api';

interface CropHealthPanelProps {
  selectedField: SavedField | null;
  cropHealth: CropHealthResponse | null;
  loading: boolean;
  error: string | null;
  startDate: string;
  endDate: string;
  onDateRangeChange: (start: string, end: string) => void;
  onRefreshSync: () => void;
  onRequireAuth: () => void;
  isAuthenticated: boolean;
}

const TIER_STYLES: Record<string, string> = {
  high: 'bg-[#E5F2EA] text-[#1D5B39] border-[#BBDCC7]',
  medium: 'bg-[#F5EFE2] text-[#7D571D] border-[#E3D3B1]',
  low: 'bg-[#FBEAE7] text-[#942919] border-[#EBC0B8]',
  unusable: 'bg-[#ECEAE3] text-[#55635A] border-[#D0CCC0]',
};

const STATUS_LABELS: Record<string, string> = {
  anomaly_drop: 'Unusual Vegetation Drop',
  watch_decline: 'Mild Decline — Watch',
  improving: 'Improving Canopy Vigor',
  stable: 'Stable Within Baseline',
  single_observation_only: 'Single Clear Observation',
  insufficient_clear_evidence: 'Insufficient Clear Observations (Clouded)',
  no_observations: 'No Acquisitions Found',
};

export function CropHealthPanel({
  selectedField,
  cropHealth,
  loading,
  error,
  startDate,
  endDate,
  onDateRangeChange,
  onRefreshSync,
  onRequireAuth,
  isAuthenticated,
}: CropHealthPanelProps) {
  if (!isAuthenticated) {
    return (
      <div className="rounded-xl border border-[#D8D5C9] bg-white p-6 space-y-3">
        <h2 className="text-base font-semibold">Satellite Crop Health Monitoring</h2>
        <p className="text-sm text-[#55635A]">
          Sign in and select or draw a field polygon to run windowed Sentinel-2 L2A extraction
          (NDVI, NDWI, NDMI, NDRE) with SCL cloud and shadow masking.
        </p>
        <button
          type="button"
          onClick={onRequireAuth}
          className="rounded-lg bg-[#224C37] px-4 py-2 text-sm font-medium text-white hover:bg-[#193A29]"
        >
          Sign In / Create Account
        </button>
      </div>
    );
  }

  if (!selectedField) {
    return (
      <div className="rounded-xl border border-[#D8D5C9] bg-white p-6">
        <h2 className="text-base font-semibold">Satellite Crop Health Monitoring</h2>
        <p className="mt-1 text-sm text-[#55635A]">
          Select a saved field (or draw a new farmland boundary in the Agricultural Map tab) to inspect Sentinel-2 vegetation trends.
        </p>
      </div>
    );
  }

  const latest = cropHealth?.latest_usable_observation ?? null;
  const trend = cropHealth?.trend_and_anomaly;

  const chartData = (cropHealth?.observations ?? []).map((obs) => ({
    date: obs.acquisition_date ?? obs.scene_id,
    ndvi: obs.quality.usable_for_decision ? obs.indices.ndvi.mean : null,
    ndmi: obs.quality.usable_for_decision ? obs.indices.ndmi.mean : null,
    ndre: obs.quality.usable_for_decision ? obs.indices.ndre.mean : null,
    ndwi: obs.quality.usable_for_decision ? obs.indices.ndwi.mean : null,
  }));

  return (
    <div className="space-y-5">
      {/* Control Header */}
      <div className="rounded-xl border border-[#D8D5C9] bg-white p-4 flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <Satellite className="h-4 w-4 text-[#224C37]" />
            <h2 className="text-base font-semibold">
              {selectedField.name} — Sentinel-2 Crop Health
            </h2>
          </div>
          <p className="text-xs text-[#55635A] mt-0.5">
            10–20 m field-polygon extraction with Scene Classification Layer (SCL) cloud &amp; shadow masking
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs">
          <input
            type="date"
            value={startDate}
            max={endDate}
            onChange={(e) => onDateRangeChange(e.target.value, endDate)}
            className="rounded-md border border-[#D8D5C9] bg-[#FAF9F5] px-2.5 py-1.5"
          />
          <span className="text-[#647369]">to</span>
          <input
            type="date"
            value={endDate}
            min={startDate}
            onChange={(e) => onDateRangeChange(startDate, e.target.value)}
            className="rounded-md border border-[#D8D5C9] bg-[#FAF9F5] px-2.5 py-1.5"
          />
          <button
            type="button"
            disabled={loading}
            onClick={onRefreshSync}
            className="inline-flex items-center gap-1.5 rounded-lg bg-[#224C37] px-3 py-1.5 font-medium text-white hover:bg-[#193A29] disabled:opacity-60"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            {loading ? 'Extracting COGs...' : 'Sync Sentinel-2'}
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-[#E2B4A8] bg-[#FDF2EF] p-4 text-sm text-[#8F2D19]">
          <strong>Extraction error:</strong> {error}
        </div>
      )}

      {loading && !cropHealth && (
        <div className="rounded-xl border border-[#D8D5C9] bg-white p-6 text-sm text-[#55635A]">
          Streaming Sentinel-2 L2A Cloud-Optimized GeoTIFF windows for {selectedField.name}...
        </div>
      )}

      {cropHealth && (
        <>
          {/* Latest Clear Spectral Indices */}
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {[
              {
                key: 'ndvi',
                label: 'NDVI (Greenness)',
                formula: '(B08 − B04) / (B08 + B04)',
                stats: latest?.indices.ndvi,
              },
              {
                key: 'ndmi',
                label: 'NDMI (Canopy Moisture)',
                formula: '(B08 − B11) / (B08 + B11)',
                stats: latest?.indices.ndmi,
              },
              {
                key: 'ndre',
                label: 'NDRE (Red-Edge Chlorophyll)',
                formula: '(B08 − B05) / (B08 + B05)',
                stats: latest?.indices.ndre,
              },
              {
                key: 'ndwi',
                label: 'NDWI (Surface Water)',
                formula: '(B03 − B08) / (B03 + B08)',
                stats: latest?.indices.ndwi,
              },
            ].map((item) => (
              <div key={item.key} className="rounded-xl border border-[#D8D5C9] bg-white p-4">
                <div className="text-xs font-medium text-[#55635A]">{item.label}</div>
                <p className="mt-2 text-2xl font-semibold">
                  {item.stats?.mean !== null && item.stats?.mean !== undefined
                    ? item.stats.mean.toFixed(3)
                    : '—'}
                </p>
                <p className="mt-1 text-[11px] text-[#445249]">
                  {item.stats?.p10 !== null && item.stats?.p10 !== undefined
                    ? `P10–P90: ${item.stats.p10.toFixed(2)} to ${item.stats.p90?.toFixed(2)} · σ=${item.stats.std?.toFixed(2)}`
                    : 'No usable clear observation'}
                </p>
                <div className="mt-2 font-mono text-[10px] text-[#647369]">{item.formula}</div>
              </div>
            ))}
          </div>

          {/* Trend / Anomaly Assessment + Data Distinction */}
          {trend && (
            <div className="grid gap-4 lg:grid-cols-12">
              <div className="lg:col-span-7 rounded-xl border border-[#D8D5C9] bg-white p-4 space-y-2.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    {trend.status === 'anomaly_drop' ? (
                      <ShieldAlert className="h-4 w-4 text-[#942919]" />
                    ) : (
                      <Activity className="h-4 w-4 text-[#224C37]" />
                    )}
                    <h3 className="text-sm font-semibold">
                      {STATUS_LABELS[trend.status] ?? trend.status}
                    </h3>
                  </div>
                  <span
                    className={`rounded border px-2 py-0.5 text-[11px] font-medium uppercase ${
                      TIER_STYLES[trend.confidence] ?? TIER_STYLES.unusable
                    }`}
                  >
                    Confidence: {trend.confidence}
                  </span>
                </div>

                <p className="text-xs text-[#2A382F]">{trend.explanation}</p>

                <div className="grid grid-cols-3 gap-2 rounded-lg bg-[#FAF9F5] border border-[#ECE9DF] p-2.5 text-xs">
                  <div>
                    <div className="text-[#647369]">Usable / Total</div>
                    <div className="font-semibold">
                      {trend.usable_observation_count} / {trend.total_observation_count}
                    </div>
                  </div>
                  <div>
                    <div className="text-[#647369]">Field Baseline NDVI</div>
                    <div className="font-semibold">
                      {trend.baseline_ndvi_mean !== null ? trend.baseline_ndvi_mean.toFixed(3) : '—'}
                    </div>
                  </div>
                  <div>
                    <div className="text-[#647369]">Weekly Slope</div>
                    <div className="font-semibold">
                      {trend.ndvi_slope_per_week !== null
                        ? `${trend.ndvi_slope_per_week >= 0 ? '+' : ''}${trend.ndvi_slope_per_week.toFixed(3)}/wk`
                        : '—'}
                    </div>
                  </div>
                </div>

                <ul className="list-disc pl-4 text-xs text-[#445249] space-y-1">
                  {trend.recommendations.map((rec, i) => (
                    <li key={i}>{rec}</li>
                  ))}
                </ul>
              </div>

              <div className="lg:col-span-5 rounded-xl border border-[#D8D5C9] bg-[#FAF9F5] p-4 space-y-2 text-xs">
                <div className="flex items-center gap-1.5 font-semibold text-[#1A241E]">
                  <Info className="h-4 w-4 text-[#224C37]" />
                  Satellite Measurement &amp; Provenance Distinction
                </div>
                <p className="text-[#2D3B33]">
                  <strong>Field Analytics:</strong> {cropHealth.data_distinction.field_analytics_source}
                </p>
                <p className="text-[#2D3B33]">
                  <strong>Visual Map Overlay:</strong>{' '}
                  {cropHealth.data_distinction.visual_map_overlay_source}
                </p>
                <p className="text-[#6B5A45]">
                  <strong>Radar Fallback:</strong> {cropHealth.data_distinction.sar_fallback_status}
                </p>
              </div>
            </div>
          )}

          {/* Time-Series Chart */}
          <div className="rounded-xl border border-[#D8D5C9] bg-white p-4">
            <h3 className="text-sm font-semibold">Field-Level Spectral Index History</h3>
            <p className="text-xs text-[#55635A] mb-3">
              Derived exclusively from clear Sentinel-2 pixels inside the field boundary (gaps indicate clouded acquisitions — no synthetic interpolation applied)
            </p>
            {chartData.length > 0 ? (
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={chartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#ECE8DC" />
                    <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                    <YAxis domain={[-0.6, 1.0]} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: '12px' }} />
                    <Line
                      type="monotone"
                      dataKey="ndvi"
                      name="NDVI"
                      stroke="#15803D"
                      strokeWidth={2.5}
                      connectNulls={false}
                    />
                    <Line
                      type="monotone"
                      dataKey="ndmi"
                      name="NDMI"
                      stroke="#0284C7"
                      strokeWidth={2}
                      connectNulls={false}
                    />
                    <Line
                      type="monotone"
                      dataKey="ndre"
                      name="NDRE"
                      stroke="#D97706"
                      strokeWidth={2}
                      connectNulls={false}
                    />
                    <Line
                      type="monotone"
                      dataKey="ndwi"
                      name="NDWI"
                      stroke="#6366F1"
                      strokeWidth={1.5}
                      connectNulls={false}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <p className="text-xs text-[#55635A]">No Sentinel-2 scenes available in this window.</p>
            )}
          </div>

          {/* Scene Quality & Provenance Table */}
          <div className="rounded-xl border border-[#D8D5C9] bg-white overflow-hidden">
            <div className="border-b border-[#E7E4DA] bg-[#FAF9F5] px-4 py-3">
              <h3 className="text-sm font-semibold">
                Acquisition Log &amp; Evidence-Quality Breakdown
              </h3>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-[#E7E4DA] bg-[#FAF9F5] text-[#55635A]">
                  <tr>
                    <th className="px-4 py-2.5">Date</th>
                    <th className="px-4 py-2.5">Scene ID</th>
                    <th className="px-4 py-2.5">Clear Pixels</th>
                    <th className="px-4 py-2.5">Tile Cloud</th>
                    <th className="px-4 py-2.5">NDVI</th>
                    <th className="px-4 py-2.5">NDMI</th>
                    <th className="px-4 py-2.5">NDRE</th>
                    <th className="px-4 py-2.5">Evidence Quality</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#EFECE2]">
                  {cropHealth.observations.map((obs) => (
                    <tr key={obs.scene_id} className="hover:bg-[#FAF9F5]">
                      <td className="px-4 py-2.5 font-medium">{obs.acquisition_date ?? '—'}</td>
                      <td className="px-4 py-2.5 font-mono text-[11px]">{obs.scene_id}</td>
                      <td className="px-4 py-2.5">
                        {obs.valid_pixel_count}/{obs.total_polygon_pixels} (
                        {(obs.quality.valid_pixel_ratio * 100).toFixed(0)}%)
                      </td>
                      <td className="px-4 py-2.5">
                        {obs.tile_cloud_cover_pct !== null
                          ? `${obs.tile_cloud_cover_pct.toFixed(1)}%`
                          : '—'}
                      </td>
                      <td className="px-4 py-2.5 font-mono">
                        {obs.indices.ndvi.mean !== null ? obs.indices.ndvi.mean.toFixed(3) : '—'}
                      </td>
                      <td className="px-4 py-2.5 font-mono">
                        {obs.indices.ndmi.mean !== null ? obs.indices.ndmi.mean.toFixed(3) : '—'}
                      </td>
                      <td className="px-4 py-2.5 font-mono">
                        {obs.indices.ndre.mean !== null ? obs.indices.ndre.mean.toFixed(3) : '—'}
                      </td>
                      <td className="px-4 py-2.5">
                        <span
                          title={obs.quality.reasons.join(' ')}
                          className={`inline-block rounded border px-2 py-0.5 text-[11px] font-medium ${
                            TIER_STYLES[obs.quality.confidence_tier] ?? TIER_STYLES.unusable
                          }`}
                        >
                          {obs.quality.evidence_quality_score.toFixed(2)} ({obs.quality.confidence_tier})
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
