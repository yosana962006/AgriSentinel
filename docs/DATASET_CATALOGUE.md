# AgriSentinel Dataset & External API Catalogue

Every external data source used by AgriSentinel is documented below with its source URL, data owner, license, spatial/temporal resolution, credential requirements, and scientific limitations.

## 1. Keyless Public Sources (Enabled by Default)

| Dataset / API | Owner | Source URL | License | Spatial Resolution | Temporal Resolution | Limitations | Intended Usage |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Open-Meteo Forecast & Historical Archive** | Open-Meteo / National Weather Services (ECMWF/ERA5) | `https://api.open-meteo.com/v1/forecast` & `https://archive-api.open-meteo.com/v1/archive` | CC BY 4.0 (Non-commercial free tier) | ~9–25 km gridded NWP / reanalysis | Hourly / Daily | Gridded forecast/reanalysis, not a field rain gauge; commercial deployment requires paid plan | Current weather, rainfall/temp forecasts, FAO-56 `ET0`, historical climate baselines |
| **NASA POWER Agroclimatology (`AG`)** | NASA Langley Research Center | `https://power.larc.nasa.gov/api/temporal/daily/point` | Public Domain | 0.5° × 0.625° (~50 km) | Daily / Monthly / Climatology (1981–present) | Coarse ~50 km grid cell | Solar irradiance, historical temperature/rainfall baselines, yield features |
| **Element84 Earth Search STAC (Sentinel-2 L2A COGs)** | ESA Copernicus / AWS Open Data / Element84 | `https://earth-search.aws.element84.com/v1` | Copernicus Open Data Terms | 10 m (`B02/B03/B04/B08`), 20 m (`B05/B11/SCL`) | ~5-day revisit (cloud-dependent) | Optical imagery degraded by cloud cover; requires `SCL` cloud/shadow masking | Field-level NDVI, NDWI, NDMI, NDRE time-series & observation quality scoring |
| **ISRIC SoilGrids v2.0** | ISRIC — World Soil Information | `https://rest.isric.org/soilgrids/v2.0/properties/query` | CC BY 4.0 | 250 m | Static predicted soil baseline | Beta SLA with 5 requests/min fair-use cap; does **not** measure live field NPK | Baseline pH, SOC, sand/silt/clay fractions, water-holding advisory |
| **NDMA SACHET Integrated Alert System** | National Disaster Management Authority (India) / IMD / CWC / SDMAs | `https://sachet.ndma.gov.in/cap_public_website/rss/rss_india.xml` | Official Public Emergency Alerts | District / State / CAP Polygons | Real-time RSS / CAP 1.2 | Official public safety warnings only; parser must handle XSLT/HTML wrappers cleanly | Heavy rainfall, cyclone, flood, lightning, heatwave alerts |
| **OpenStreetMap Nominatim** | OpenStreetMap Foundation | `https://nominatim.openstreetmap.org/search` | ODbL 1.0 | Village / Town / District / PIN code | Live | Subject to OSM coverage & 1 req/sec policy | Geographical search & reverse geocoding |
| **FAOSTAT Crops & Livestock Products (`QCL`)** | Food and Agriculture Organization (FAO) | `https://bulks-faostat.fao.org/production/Production_Crops_Livestock_E_All_Data_(Normalized).zip` | FAO Open Data | National (India) | Annual (1961–latest published) | National annual statistics only; cannot represent field-level yield | Macro yield reference & dynamic dataset verification |

## 2. Optional Credentialed Sources (Modular Adapters)

| Dataset / API | Owner | Env Variables Required | Spatial Resolution | Intended Usage & Notes |
| :--- | :--- | :--- | :--- | :--- |
| **Data.gov.in / DES India Crop Statistics** | Ministry of Agriculture & Farmers Welfare, Govt. of India | `DATA_GOV_IN_API_KEY` | District-level (Seasonal/Annual) | Dynamic historical district crop area, production, and yield ingestion |
| **Copernicus Data Space Ecosystem (CDSE)** | European Space Agency / Copernicus | `CDSE_USERNAME`, `CDSE_PASSWORD` | 10 m (`Sentinel-1` SAR / `Sentinel-2`) | Direct product downloads & Sentinel-1 SAR radar backscatter when optical scenes are clouded |
| **Microsoft Planetary Computer (`sentinel-1-rtc`)** | Microsoft / ESA | `PLANETARY_COMPUTER_API_KEY` (optional tier) | 10 m RTC SAR | Terrain-corrected Sentinel-1 VV/VH backscatter |
| **Bhashini ULCA / AI4Bharat** | Digital India Bhashini / IIT Madras AI4Bharat | `BHASHINI_USER_ID`, `BHASHINI_API_KEY`, `BHASHINI_PIPELINE_ID` | N/A | Hosted Indian-language ASR, translation, and TTS across 11+ languages |

## 3. Leaf Disease Computer Vision Benchmarks (Planned in Phase 5)

| Dataset | Source | License | Limitations |
| :--- | :--- | :--- | :--- |
| **PlantVillage** | `spMohanty/PlantVillage-Dataset` / Hugging Face `mohanty/PlantVillage` | CC BY-SA 3.0 | Controlled lab backgrounds; requires cross-domain evaluation on field photos |
| **PlantDoc** | `pratikkayal/PlantDoc-Object-Detection-Dataset` | CC BY 4.0 | ~2,598 unconstrained internet-scraped leaf images; smaller sample size |
