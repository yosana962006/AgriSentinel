import { useEffect, useMemo, useState } from 'react';
import area from '@turf/area';
import type { LatLngExpression } from 'leaflet';
import {
  CircleMarker,
  MapContainer,
  Marker,
  Polygon,
  Polyline,
  Popup,
  TileLayer,
  useMap,
  useMapEvents,
} from 'react-leaflet';
import L from 'leaflet';
import {
  Check,
  Crosshair,
  Layers,
  MapPin,
  Pencil,
  RotateCcw,
  Save,
  Search,
  Trash2,
} from 'lucide-react';
import { reverseGeocodePoint, searchLocation } from '../services/api';
import type {
  FieldCreatePayload,
  GeoJsonPolygon,
  GeoSearchResult,
  HazardAlert,
  SavedField,
} from '../types/api';

// Fix default Leaflet marker icon paths under Vite bundling
import markerIcon2x from 'leaflet/dist/images/marker-icon-2x.png';
import markerIcon from 'leaflet/dist/images/marker-icon.png';
import markerShadow from 'leaflet/dist/images/marker-shadow.png';

L.Icon.Default.mergeOptions({
  iconRetinaUrl: markerIcon2x,
  iconUrl: markerIcon,
  shadowUrl: markerShadow,
});

interface AgriculturalMapProps {
  savedFields: SavedField[];
  selectedFieldId: number | null;
  activePoint: { lat: number; lon: number; label: string };
  hazards: HazardAlert[];
  isAuthenticated: boolean;
  startDate: string;
  endDate: string;
  onDateRangeChange: (start: string, end: string) => void;
  onSelectPoint: (lat: number, lon: number, label: string) => void;
  onSelectField: (field: SavedField) => void;
  onSaveField: (payload: FieldCreatePayload) => Promise<void>;
  onRequireAuth: () => void;
}

type BaseLayerId = 'osm' | 'satellite';
type OverlayLayerId = 'none' | 'gibs_ndvi' | 'gibs_lst';

const CROP_OPTIONS = [
  'Rice',
  'Wheat',
  'Maize',
  'Cotton',
  'Sugarcane',
  'Groundnut',
  'Sorghum / Jowar',
  'Pearl Millet / Bajra',
  'Soybean',
  'Pulses',
  'Tomato',
  'Banana',
  'Other',
];

function MapViewportController({
  target,
  zoom = 14,
}: {
  target: { lat: number; lon: number; seq: number } | null;
  zoom?: number;
}) {
  const map = useMap();
  useEffect(() => {
    if (target) {
      map.flyTo([target.lat, target.lon], zoom, { duration: 0.75 });
    }
  }, [map, target, zoom]);
  return null;
}

function MapClickHandler({
  drawing,
  onAddVertex,
  onInspectPoint,
}: {
  drawing: boolean;
  onAddVertex: (lat: number, lon: number) => void;
  onInspectPoint: (lat: number, lon: number) => void;
}) {
  useMapEvents({
    click(e) {
      if (drawing) {
        onAddVertex(Number(e.latlng.lat.toFixed(6)), Number(e.latlng.lng.toFixed(6)));
      } else {
        onInspectPoint(Number(e.latlng.lat.toFixed(6)), Number(e.latlng.lng.toFixed(6)));
      }
    },
  });
  return null;
}

function toGeoJsonPolygon(vertices: Array<[number, number]>): GeoJsonPolygon | null {
  if (vertices.length < 3) return null;
  const ring = vertices.map(([lat, lon]) => [lon, lat]);
  ring.push([vertices[0][1], vertices[0][0]]);
  return {
    type: 'Polygon',
    coordinates: [ring],
  };
}

function safeGibsDate(isoDate: string): string {
  // NASA GIBS MODIS composites lag by a few days; clamp to <= 10 days before today for reliable tile rendering
  const maxSafe = new Date(Date.now() - 10 * 86400 * 1000);
  const parsed = new Date(isoDate);
  if (Number.isNaN(parsed.getTime()) || parsed > maxSafe) {
    return maxSafe.toISOString().slice(0, 10);
  }
  return isoDate;
}

export function AgriculturalMap({
  savedFields,
  selectedFieldId,
  activePoint,
  hazards,
  isAuthenticated,
  startDate,
  endDate,
  onDateRangeChange,
  onSelectPoint,
  onSelectField,
  onSaveField,
  onRequireAuth,
}: AgriculturalMapProps) {
  const [searchText, setSearchText] = useState('');
  const [searchResults, setSearchResults] = useState<GeoSearchResult[]>([]);
  const [searching, setSearching] = useState(false);
  const [searchError, setSearchError] = useState<string | null>(null);
  const [gpsStatus, setGpsStatus] = useState<string | null>(null);

  const [baseLayer, setBaseLayer] = useState<BaseLayerId>('satellite');
  const [overlayLayer, setOverlayLayer] = useState<OverlayLayerId>('none');
  const [showHazards, setShowHazards] = useState(true);
  const [flyTarget, setFlyTarget] = useState<{ lat: number; lon: number; seq: number } | null>(null);

  // Polygon drawing state
  const [drawing, setDrawing] = useState(false);
  const [vertices, setVertices] = useState<Array<[number, number]>>([]);
  const [boundaryClosed, setBoundaryClosed] = useState(false);

  // Save field form state
  const [fieldName, setFieldName] = useState('');
  const [cropType, setCropType] = useState('Rice');
  const [season, setSeason] = useState('Kharif');
  const [sowingDate, setSowingDate] = useState('');
  const [stateName, setStateName] = useState('');
  const [districtName, setDistrictName] = useState('');
  const [savingField, setSavingField] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);

  const draftGeoJson = useMemo(() => toGeoJsonPolygon(vertices), [vertices]);
  const draftAreaHectares = useMemo(() => {
    if (!draftGeoJson) return 0;
    try {
      return area({ type: 'Feature', properties: {}, geometry: draftGeoJson }) / 10000;
    } catch {
      return 0;
    }
  }, [draftGeoJson]);

  const gibsDate = useMemo(() => safeGibsDate(endDate), [endDate]);

  async function handleSearchSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (searchText.trim().length < 2) return;
    setSearching(true);
    setSearchError(null);
    try {
      const resp = await searchLocation(searchText.trim());
      setSearchResults(resp.results);
      if (resp.results.length === 0) {
        setSearchError('No matching location found. Try district, PIN code, or "lat, lon".');
      } else if (resp.results.length === 1) {
        chooseSearchResult(resp.results[0]);
      }
    } catch (err: unknown) {
      setSearchError(err instanceof Error ? err.message : 'Location search failed.');
    } finally {
      setSearching(false);
    }
  }

  function chooseSearchResult(res: GeoSearchResult) {
    setSearchResults([]);
    setFlyTarget((prev) => ({ lat: res.lat, lon: res.lon, seq: (prev?.seq ?? 0) + 1 }));
    onSelectPoint(res.lat, res.lon, res.display_name);
    if (res.state) setStateName(res.state);
    if (res.district) setDistrictName(res.district);
  }

  function handleGpsLocate() {
    if (!('geolocation' in navigator)) {
      setGpsStatus('Device GPS geolocation is not supported in this browser.');
      return;
    }
    setGpsStatus('Requesting device GPS location...');
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        const lat = Number(pos.coords.latitude.toFixed(6));
        const lon = Number(pos.coords.longitude.toFixed(6));
        setGpsStatus(`GPS locked (±${Math.round(pos.coords.accuracy)} m)`);
        setFlyTarget((prev) => ({ lat, lon, seq: (prev?.seq ?? 0) + 1 }));
        onSelectPoint(lat, lon, `GPS Location (${lat}, ${lon})`);
      },
      (err) => {
        setGpsStatus(`GPS permission denied or unavailable: ${err.message}`);
      },
      { enableHighAccuracy: true, timeout: 10000 },
    );
  }

  function startDrawing() {
    setDrawing(true);
    setBoundaryClosed(false);
    setVertices([]);
    setSaveError(null);
  }

  async function finishDrawing() {
    if (vertices.length < 3) {
      setSaveError('Plot at least 3 corner points to form a field boundary.');
      return;
    }
    setDrawing(false);
    setBoundaryClosed(true);
    const avgLat = vertices.reduce((acc, v) => acc + v[0], 0) / vertices.length;
    const avgLon = vertices.reduce((acc, v) => acc + v[1], 0) / vertices.length;
    try {
      const rev = await reverseGeocodePoint(avgLat, avgLon);
      if (rev.state && !stateName) setStateName(rev.state);
      if (rev.district && !districtName) setDistrictName(rev.district);
    } catch {
      // Optional enrichment; ignore transient reverse-geocoding error
    }
  }

  function clearDraft() {
    setDrawing(false);
    setBoundaryClosed(false);
    setVertices([]);
    setSaveError(null);
  }

  async function handleSaveFieldSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!isAuthenticated) {
      onRequireAuth();
      return;
    }
    if (!draftGeoJson) {
      setSaveError('Draw a valid polygon with at least 3 points first.');
      return;
    }
    setSavingField(true);
    setSaveError(null);
    try {
      await onSaveField({
        name: fieldName.trim(),
        crop_type: cropType || null,
        season: season || null,
        sowing_date: sowingDate || null,
        state: stateName.trim() || null,
        district: districtName.trim() || null,
        geometry: draftGeoJson,
      });
      setFieldName('');
      clearDraft();
    } catch (err: unknown) {
      setSaveError(err instanceof Error ? err.message : 'Unable to save field.');
    } finally {
      setSavingField(false);
    }
  }

  return (
    <div className="space-y-4">
      {/* Top Toolbar: Location Search, GPS, Date Range, Drawing Controls */}
      <div className="rounded-xl border border-[#D8D5C9] bg-white p-4 space-y-3">
        <div className="flex flex-wrap items-center gap-3">
          <form onSubmit={handleSearchSubmit} className="relative flex-1 min-w-[260px]">
            <div className="flex items-center gap-2">
              <div className="relative flex-1">
                <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#647369]" />
                <input
                  type="text"
                  value={searchText}
                  onChange={(e) => setSearchText(e.target.value)}
                  placeholder="Search village, district, state, PIN code, or '11.0168, 76.9558'"
                  className="w-full rounded-lg border border-[#D0CCC0] bg-[#FAF9F5] pl-9 pr-3 py-2 text-sm focus:border-[#224C37] focus:bg-white focus:outline-none"
                />
              </div>
              <button
                type="submit"
                disabled={searching}
                className="rounded-lg bg-[#224C37] px-3.5 py-2 text-sm font-medium text-white hover:bg-[#193A29] disabled:opacity-60"
              >
                {searching ? 'Searching...' : 'Locate'}
              </button>
            </div>

            {searchResults.length > 1 && (
              <div className="absolute left-0 right-0 top-full z-[900] mt-1 max-h-60 overflow-y-auto rounded-lg border border-[#D8D5C9] bg-white shadow-lg">
                {searchResults.map((res, idx) => (
                  <button
                    key={`${res.lat}-${res.lon}-${idx}`}
                    type="button"
                    onClick={() => chooseSearchResult(res)}
                    className="flex w-full items-start gap-2 border-b border-[#F0EDE4] px-3 py-2 text-left text-xs hover:bg-[#F5F3EC] last:border-b-0"
                  >
                    <MapPin className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#224C37]" />
                    <span>{res.display_name}</span>
                  </button>
                ))}
              </div>
            )}
          </form>

          <button
            type="button"
            onClick={handleGpsLocate}
            className="inline-flex items-center gap-1.5 rounded-lg border border-[#D0CCC0] bg-white px-3 py-2 text-sm font-medium text-[#2A382F] hover:bg-[#F4F2EC]"
          >
            <Crosshair className="h-4 w-4 text-[#224C37]" />
            Use Device GPS
          </button>

          {!drawing ? (
            <button
              type="button"
              onClick={startDrawing}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[#224C37] bg-[#E8F2EC] px-3 py-2 text-sm font-medium text-[#1C4732] hover:bg-[#DCECE2]"
            >
              <Pencil className="h-4 w-4" />
              Draw Field Boundary
            </button>
          ) : (
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                onClick={finishDrawing}
                className="inline-flex items-center gap-1 rounded-lg bg-[#224C37] px-3 py-2 text-sm font-medium text-white hover:bg-[#193A29]"
              >
                <Check className="h-4 w-4" />
                Finish ({vertices.length} pts)
              </button>
              <button
                type="button"
                onClick={() => setVertices((prev) => prev.slice(0, -1))}
                disabled={vertices.length === 0}
                className="inline-flex items-center gap-1 rounded-lg border border-[#D0CCC0] px-2.5 py-2 text-xs font-medium hover:bg-[#F4F2EC] disabled:opacity-40"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                Undo
              </button>
              <button
                type="button"
                onClick={clearDraft}
                className="inline-flex items-center gap-1 rounded-lg border border-[#E2B4A8] px-2.5 py-2 text-xs font-medium text-[#8F2D19] hover:bg-[#FDF2EF]"
              >
                <Trash2 className="h-3.5 w-3.5" />
                Cancel
              </button>
            </div>
          )}
        </div>

        {/* Layer Controls + Historical Date Range */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[#ECE9DF] pt-3 text-xs">
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1 font-medium text-[#445249]">
              <Layers className="h-3.5 w-3.5" />
              Base:
            </span>
            {(['osm', 'satellite'] as BaseLayerId[]).map((id) => (
              <button
                key={id}
                type="button"
                onClick={() => setBaseLayer(id)}
                className={`rounded-md px-2.5 py-1 font-medium ${
                  baseLayer === id
                    ? 'bg-[#224C37] text-white'
                    : 'border border-[#D8D5C9] bg-[#FAF9F5] text-[#445249]'
                }`}
              >
                {id === 'osm' ? 'OpenStreetMap' : 'Satellite Imagery'}
              </button>
            ))}

            <span className="ml-2 font-medium text-[#445249]">Scientific Layer:</span>
            <select
              value={overlayLayer}
              onChange={(e) => setOverlayLayer(e.target.value as OverlayLayerId)}
              className="rounded-md border border-[#D8D5C9] bg-[#FAF9F5] px-2.5 py-1 text-xs text-[#1A241E]"
            >
              <option value="none">None (Field Boundaries Only)</option>
              <option value="gibs_ndvi">NASA GIBS MODIS Terra 8-Day NDVI ({gibsDate})</option>
              <option value="gibs_lst">NASA GIBS MODIS Land Surface Temp ({gibsDate})</option>
            </select>

            <label className="ml-2 inline-flex items-center gap-1.5 cursor-pointer text-[#3C4A41]">
              <input
                type="checkbox"
                checked={showHazards}
                onChange={(e) => setShowHazards(e.target.checked)}
                className="accent-[#224C37]"
              />
              NDMA SACHET Alerts ({hazards.length})
            </label>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <span className="font-medium text-[#445249]">Observation Window:</span>
            <input
              type="date"
              value={startDate}
              max={endDate}
              onChange={(e) => onDateRangeChange(e.target.value, endDate)}
              className="rounded-md border border-[#D8D5C9] bg-[#FAF9F5] px-2 py-1 text-xs"
            />
            <span className="text-[#647369]">to</span>
            <input
              type="date"
              value={endDate}
              min={startDate}
              onChange={(e) => onDateRangeChange(startDate, e.target.value)}
              className="rounded-md border border-[#D8D5C9] bg-[#FAF9F5] px-2 py-1 text-xs"
            />
          </div>
        </div>

        {(searchError || gpsStatus || drawing) && (
          <div className="flex flex-wrap items-center gap-3 text-xs">
            {searchError && <span className="text-[#8F2D19]">{searchError}</span>}
            {gpsStatus && <span className="text-[#224C37]">{gpsStatus}</span>}
            {drawing && (
              <span className="rounded bg-[#E8F2EC] px-2.5 py-1 font-medium text-[#1C4732]">
                Drawing mode active: click corners of your farmland on the map.
                {draftAreaHectares > 0 &&
                  ` Live estimate: ${draftAreaHectares.toFixed(2)} ha (${(
                    draftAreaHectares * 2.47105
                  ).toFixed(2)} acres)`}
              </span>
            )}
          </div>
        )}
      </div>

      {/* Main Map + Boundary Save Drawer */}
      <div className="grid gap-4 lg:grid-cols-12">
        <div
          className={`${
            boundaryClosed || vertices.length >= 3 ? 'lg:col-span-8' : 'lg:col-span-12'
          } rounded-xl border border-[#D8D5C9] bg-white overflow-hidden shadow-xs`}
        >
          <div className={`h-[470px] w-full relative ${drawing ? 'cursor-crosshair' : ''}`}>
            <MapContainer
              center={[activePoint.lat, activePoint.lon]}
              zoom={13}
              className="h-full w-full"
            >
              <MapViewportController target={flyTarget} />
              <MapClickHandler
                drawing={drawing}
                onAddVertex={(lat, lon) => setVertices((prev) => [...prev, [lat, lon]])}
                onInspectPoint={(lat, lon) => onSelectPoint(lat, lon, `Map Point (${lat}, ${lon})`)}
              />

              {baseLayer === 'osm' ? (
                <TileLayer
                  attribution="&copy; OpenStreetMap contributors"
                  url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
                />
              ) : (
                <TileLayer
                  attribution="Tiles &copy; Esri &mdash; Source: Esri, Maxar, Earthstar Geographics"
                  url="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"
                />
              )}

              {overlayLayer === 'gibs_ndvi' && (
                <TileLayer
                  opacity={0.62}
                  maxNativeZoom={9}
                  attribution="NASA GIBS MODIS Terra 8-Day NDVI"
                  url={`https://gibs.earthdata.nasa.gov/wmts/epsg3857/best/MODIS_Terra_NDVI_8Day/default/${gibsDate}/GoogleMapsCompatible_Level9/{z}/{y}/{x}.png`}
                />
              )}

              {overlayLayer === 'gibs_lst' && (
                <TileLayer
                  opacity={0.62}
                  maxNativeZoom={7}
                  attribution="NASA GIBS MODIS Terra Land Surface Temp (Day)"
                  url={`https://gibs.earthdata.nasa.gov/wmts/epsg3857/best/MODIS_Terra_L3_Land_Surface_Temp_Daily_Day/default/${gibsDate}/GoogleMapsCompatible_Level7/{z}/{y}/{x}.png`}
                />
              )}

              {/* Active inspection marker */}
              <Marker position={[activePoint.lat, activePoint.lon]}>
                <Popup>
                  <div className="text-xs space-y-0.5">
                    <strong>{activePoint.label}</strong>
                    <div className="font-mono">
                      {activePoint.lat.toFixed(5)}, {activePoint.lon.toFixed(5)}
                    </div>
                  </div>
                </Popup>
              </Marker>

              {/* Saved fields */}
              {savedFields.map((field) => {
                const ring = field.geometry.coordinates?.[0] ?? [];
                const positions: LatLngExpression[] = ring.map(([lon, lat]) => [lat, lon]);
                const isSelected = field.id === selectedFieldId;
                return (
                  <Polygon
                    key={field.id}
                    positions={positions}
                    pathOptions={{
                      color: isSelected ? '#F59E0B' : '#22C55E',
                      weight: isSelected ? 3 : 2,
                      fillOpacity: isSelected ? 0.25 : 0.14,
                    }}
                    eventHandlers={{
                      click: () => {
                        setFlyTarget((prev) => ({
                          lat: field.centroid_lat,
                          lon: field.centroid_lon,
                          seq: (prev?.seq ?? 0) + 1,
                        }));
                        onSelectField(field);
                      },
                    }}
                  >
                    <Popup>
                      <div className="text-xs space-y-1">
                        <div className="font-semibold">{field.name}</div>
                        <div>
                          Area: {field.area_hectares.toFixed(2)} ha (
                          {(field.area_hectares * 2.47105).toFixed(2)} acres)
                        </div>
                        {field.crop_type && <div>Crop: {field.crop_type}</div>}
                      </div>
                    </Popup>
                  </Polygon>
                );
              })}

              {/* In-progress or completed draft boundary */}
              {vertices.length >= 2 && !boundaryClosed && (
                <Polyline positions={vertices} pathOptions={{ color: '#F97316', weight: 2.5 }} />
              )}
              {vertices.length >= 3 && (
                <Polygon
                  positions={vertices}
                  pathOptions={{
                    color: '#F97316',
                    weight: 2.5,
                    dashArray: boundaryClosed ? undefined : '5,5',
                    fillOpacity: 0.22,
                  }}
                />
              )}
              {vertices.map(([vLat, vLon], idx) => (
                <CircleMarker
                  key={`vertex-${idx}`}
                  center={[vLat, vLon]}
                  radius={4}
                  pathOptions={{ color: '#EA580C', fillColor: '#FFF', fillOpacity: 1 }}
                />
              ))}

              {/* NDMA SACHET official alerts */}
              {showHazards &&
                hazards.map((alert, idx) => {
                  if (alert.centroid_lat === null || alert.centroid_lon === null) return null;
                  const sev = alert.severity.toUpperCase();
                  const color =
                    sev.includes('EXTREME') || sev.includes('SEVERE')
                      ? '#DC2626'
                      : sev.includes('MODERATE')
                        ? '#D97706'
                        : '#CA8A04';
                  return (
                    <CircleMarker
                      key={`${alert.identifier ?? idx}`}
                      center={[alert.centroid_lat, alert.centroid_lon]}
                      radius={7}
                      pathOptions={{ color, fillColor: color, fillOpacity: 0.65 }}
                    >
                      <Popup>
                        <div className="max-w-xs text-xs space-y-1">
                          <div className="font-semibold text-[#8F2D19]">
                            {alert.disaster_type} ({alert.severity})
                          </div>
                          <div>{alert.warning_message}</div>
                          <div className="text-[#55635A]">
                            <strong>Issuer:</strong> {alert.issuing_authority}
                          </div>
                          <div className="text-[#55635A]">
                            <strong>Valid:</strong> {alert.effective_start_time} →{' '}
                            {alert.effective_end_time}
                          </div>
                          <a
                            href={alert.source_link}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-block font-medium text-[#224C37] underline"
                          >
                            Official NDMA CAP Record
                          </a>
                        </div>
                      </Popup>
                    </CircleMarker>
                  );
                })}
            </MapContainer>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[#E7E4DA] bg-[#FAF9F5] px-4 py-2 text-[11px] text-[#55635A]">
            <span>
              Active layer source:{' '}
              {overlayLayer === 'gibs_ndvi'
                ? `NASA GIBS MODIS Terra 8-Day NDVI (${gibsDate}, 250 m)`
                : overlayLayer === 'gibs_lst'
                  ? `NASA GIBS MODIS Land Surface Temp (${gibsDate}, 1 km)`
                  : baseLayer === 'satellite'
                    ? 'Esri World Imagery'
                    : 'OpenStreetMap'}
            </span>
            <span>Click anywhere on the map to inspect local weather, soil &amp; satellite availability</span>
          </div>
        </div>

        {/* Save Field Form (shown when a polygon draft has >= 3 vertices) */}
        {(boundaryClosed || vertices.length >= 3) && (
          <div className="lg:col-span-4 rounded-xl border border-[#D8D5C9] bg-white p-4 space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold">Save Drawn Farmland</h3>
              <button
                type="button"
                onClick={clearDraft}
                className="text-xs text-[#8F2D19] hover:underline"
              >
                Clear Polygon
              </button>
            </div>

            <div className="rounded-lg bg-[#F4F7F4] border border-[#D3E3D6] p-3 text-xs space-y-1">
              <div className="font-medium text-[#1D4B32]">Geodesic Area Estimate</div>
              <div className="text-base font-bold text-[#16221B]">
                {draftAreaHectares.toFixed(2)} ha{' '}
                <span className="text-xs font-normal text-[#445249]">
                  ({(draftAreaHectares * 2.47105).toFixed(2)} acres)
                </span>
              </div>
              <div className="text-[11px] text-[#55635A]">
                Authoritative WGS84 ellipsoidal area computed on server upon saving.
              </div>
            </div>

            <form onSubmit={handleSaveFieldSubmit} className="space-y-3">
              {saveError && (
                <div className="rounded-lg border border-[#E2B4A8] bg-[#FDF2EF] px-3 py-2 text-xs text-[#8F2D19]">
                  {saveError}
                </div>
              )}

              <div>
                <label className="block text-xs font-medium text-[#3C4A41] mb-1">
                  Field Name *
                </label>
                <input
                  type="text"
                  required
                  minLength={2}
                  value={fieldName}
                  onChange={(e) => setFieldName(e.target.value)}
                  placeholder="e.g., East Canal Paddy Plot"
                  className="w-full rounded-lg border border-[#D0CCC0] px-3 py-1.5 text-sm"
                />
              </div>

              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="block text-xs font-medium text-[#3C4A41] mb-1">Crop</label>
                  <select
                    value={cropType}
                    onChange={(e) => setCropType(e.target.value)}
                    className="w-full rounded-lg border border-[#D0CCC0] bg-white px-2.5 py-1.5 text-sm"
                  >
                    {CROP_OPTIONS.map((c) => (
                      <option key={c} value={c}>
                        {c}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-medium text-[#3C4A41] mb-1">Season</label>
                  <select
                    value={season}
                    onChange={(e) => setSeason(e.target.value)}
                    className="w-full rounded-lg border border-[#D0CCC0] bg-white px-2.5 py-1.5 text-sm"
                  >
                    <option value="Kharif">Kharif</option>
                    <option value="Rabi">Rabi</option>
                    <option value="Zaid">Zaid</option>
                    <option value="Perennial">Perennial</option>
                  </select>
                </div>
              </div>

              <div>
                <label className="block text-xs font-medium text-[#3C4A41] mb-1">
                  Sowing Date (optional)
                </label>
                <input
                  type="date"
                  value={sowingDate}
                  onChange={(e) => setSowingDate(e.target.value)}
                  className="w-full rounded-lg border border-[#D0CCC0] px-3 py-1.5 text-sm"
                />
              </div>

              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="block text-xs font-medium text-[#3C4A41] mb-1">State</label>
                  <input
                    type="text"
                    value={stateName}
                    onChange={(e) => setStateName(e.target.value)}
                    placeholder="Tamil Nadu"
                    className="w-full rounded-lg border border-[#D0CCC0] px-2.5 py-1.5 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-[#3C4A41] mb-1">District</label>
                  <input
                    type="text"
                    value={districtName}
                    onChange={(e) => setDistrictName(e.target.value)}
                    placeholder="Coimbatore"
                    className="w-full rounded-lg border border-[#D0CCC0] px-2.5 py-1.5 text-sm"
                  />
                </div>
              </div>

              <button
                type="submit"
                disabled={savingField}
                className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg bg-[#224C37] px-4 py-2 text-sm font-medium text-white hover:bg-[#193A29] disabled:opacity-60"
              >
                <Save className="h-4 w-4" />
                {isAuthenticated
                  ? savingField
                    ? 'Saving Field...'
                    : 'Save Field Boundary'
                  : 'Sign In to Save Field'}
              </button>
            </form>
          </div>
        )}
      </div>
    </div>
  );
}
