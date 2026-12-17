# AgriSentinel

**An Integrated Satellite-Driven Agricultural Intelligence and Decision Support System**

AgriSentinel is a software-only agricultural decision-support platform designed around evidence-quality awareness, field-specific historical memory, cross-module conflict reconciliation, explainable machine learning, and multilingual Indian-language interaction.

## Current Project Phase

* **Phase 1 (Repository, Environment & Foundation):** Completed — repository structure, Python virtual environment, FastAPI backend with JWT authentication and geodesic field management, React + TypeScript + Leaflet frontend shell, and documentation.
* **Phase 2 (Data Source Discovery & Verification):** Completed — modular keyless adapters and automated live verification scripts for Open-Meteo, NASA POWER, Element84 Sentinel-2 L2A STAC, ISRIC SoilGrids v2.0, NDMA SACHET, OSM Nominatim, and FAOSTAT.

## Local Setup

### 1. Environment Configuration

```powershell
Copy-Item .env.example .env
```

All keyless public data sources work immediately without editing `.env`. Optional provider credentials (`DATA_GOV_IN_API_KEY`, `CDSE_USERNAME`, `CDSE_PASSWORD`, `BHASHINI_USER_ID`, `BHASHINI_API_KEY`) can be added to `.env` later without changing application code.

### 2. Backend Setup (Python 3.10+)

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
.\.venv\Scripts\uvicorn.exe backend.app.main:app --reload
```

API documentation is available at `http://127.0.0.1:8000/docs`.

### 3. Frontend Setup (Node.js 20+)

```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```

### 4. Verify External Data Sources & Run Tests

```powershell
.\.venv\Scripts\python.exe scripts\verify_apis_and_datasets.py
.\.venv\Scripts\pytest.exe -v
```

## Documentation

* [Dataset Catalogue](docs/DATASET_CATALOGUE.md)
* [System Architecture](docs/ARCHITECTURE.md)

## License

MIT License — see [LICENSE](LICENSE).
