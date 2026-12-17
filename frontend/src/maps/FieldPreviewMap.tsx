import { useState } from 'react';
import { LayersControl, MapContainer, TileLayer, Polygon, Popup } from 'react-leaflet';
import type { LatLngExpression } from 'leaflet';

const DEFAULT_CENTER: [number, number] = [11.0168, 76.9558];

const SAMPLE_REFERENCE_PARCEL: LatLngExpression[] = [
  [11.0195, 76.9525],
  [11.0195, 76.9585],
  [11.0145, 76.9585],
  [11.0145, 76.9525],
];

export function FieldPreviewMap() {
  const [selectedLayer, setSelectedLayer] = useState<'osm' | 'satellite'>('osm');

  return (
    <div className="rounded-xl border border-[#D8D5C9] bg-white overflow-hidden shadow-xs">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#E7E4DA] px-4 py-3 bg-[#FAF9F5]">
        <div>
          <h3 className="text-sm font-semibold text-[#1A241E]">
            Agricultural Map Foundation (Leaflet)
          </h3>
          <p className="text-xs text-[#55635A]">
            Reference coordinates: 11.0168° N, 76.9558° E (Coimbatore test region) · Polygon draw &amp; GPS selection scheduled in Phase 3
          </p>
        </div>
        <div className="inline-flex rounded-lg border border-[#D8D5C9] bg-white p-0.5 text-xs">
          <button
            type="button"
            onClick={() => setSelectedLayer('osm')}
            className={`rounded-md px-2.5 py-1 font-medium transition-colors ${
              selectedLayer === 'osm'
                ? 'bg-[#224C37] text-white'
                : 'text-[#445249] hover:bg-[#F1EFE7]'
            }`}
          >
            Base Map
          </button>
          <button
            type="button"
            onClick={() => setSelectedLayer('satellite')}
            className={`rounded-md px-2.5 py-1 font-medium transition-colors ${
              selectedLayer === 'satellite'
                ? 'bg-[#224C37] text-white'
                : 'text-[#445249] hover:bg-[#F1EFE7]'
            }`}
          >
            Satellite Imagery
          </button>
        </div>
      </div>

      <div className="h-[380px] w-full relative">
        <MapContainer center={DEFAULT_CENTER} zoom={14} className="h-full w-full">
          <LayersControl position="topright">
            <LayersControl.BaseLayer checked={selectedLayer === 'osm'} name="OpenStreetMap">
              <TileLayer
                attribution="&copy; OpenStreetMap contributors"
                url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
              />
            </LayersControl.BaseLayer>
            <LayersControl.BaseLayer checked={selectedLayer === 'satellite'} name="Esri World Imagery">
              <TileLayer
                attribution="Tiles &copy; Esri &mdash; Source: Esri, Maxar, Earthstar Geographics"
                url="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"
              />
            </LayersControl.BaseLayer>
          </LayersControl>

          <Polygon
            positions={SAMPLE_REFERENCE_PARCEL}
            pathOptions={{ color: '#224C37', weight: 2, fillOpacity: 0.12 }}
          >
            <Popup>
              <div className="text-xs">
                <strong>Phase 2 Calibration Bounding Box</strong>
                <br />
                Used for live Sentinel-2 STAC, Open-Meteo, NASA POWER &amp; SoilGrids API checks.
              </div>
            </Popup>
          </Polygon>
        </MapContainer>
      </div>
    </div>
  );
}
