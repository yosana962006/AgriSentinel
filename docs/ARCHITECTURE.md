# AgriSentinel Architecture Overview

## Core Design Principles

1. **Software-Only, Field-Specific Intelligence:** Operates strictly on public satellite Earth observation, gridded meteorological APIs, soil baselines, official agricultural statistics, and user-drawn polygon geometries.
2. **Observation vs. Prediction Separation:** Every API response schema distinguishes `direct_observation`, `derived_index`, `reconstructed_estimate`, `ml_prediction`, `rule_based_advisory`, and `official_warning` via `EvidenceMetadata`.
3. **Evidence-Quality Awareness:** Tracks data source, acquisition date, cloud cover, missing pixel ratio, spatial resolution, and geographic scope before surfacing recommendations.
4. **Train / Inference Separation:** Historical model training pipelines live under `ml/` and `scripts/`, saving versioned artifacts outside Git; FastAPI serves inference from validated model artifacts and live API clients.

## Component Layout

- `frontend/`: React + TypeScript + Vite + Tailwind CSS + Leaflet SPA.
- `backend/`: FastAPI REST API, JWT authentication (`bcrypt` + `PyJWT`), SQLAlchemy ORM (`User`, `Field`, `FieldMemoryRecord`, `DatasetMetadata`, `RecommendationOutcome`), and geodesic polygon measurement (`shapely` + `pyproj`).
- `geospatial/`: Modular clients for Open-Meteo, NASA POWER, ISRIC SoilGrids v2, Element84 Earth Search STAC, Copernicus CDSE, NDMA SACHET, and Sentinel-2 spectral indices (`NDVI`, `NDWI`, `NDMI`, `NDRE`, `SCL` masking).
- `ml/`: Crop health anomaly detection, leaf disease classification, FAO-56 resource optimization, yield forecasting, SHAP explainability, and ablation benchmarks.
- `voice_assistant/`: Provider-agnostic ASR/TTS registry and agricultural intent/evidence-linked response modules.
