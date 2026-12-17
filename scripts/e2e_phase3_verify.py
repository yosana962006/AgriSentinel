"""End-to-end verification script for AgriSentinel Phase 3 live endpoints."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

import httpx

PROJECT_ROOT = Path(__file__).resolve().parents[1]
VENV_PYTHON = PROJECT_ROOT / ".venv" / "Scripts" / "python.exe"


def _cleanup_dir(path: Path) -> None:
    """Retry directory removal on Windows if child process SQLite handles release slightly after exit."""
    for _ in range(10):
        try:
            if path.exists():
                shutil.rmtree(path)
            return
        except PermissionError:
            time.sleep(0.3)
    shutil.rmtree(path, ignore_errors=True)


def main() -> int:
    tmpdir = Path(tempfile.mkdtemp(prefix="agrisentinel_e2e_"))
    db_path = tmpdir / "e2e.db"
    env = os.environ.copy()
    env["DATABASE_URL"] = f"sqlite:///{db_path.as_posix()}"

    proc = subprocess.Popen(
        [
            str(VENV_PYTHON),
            "-m",
            "uvicorn",
            "backend.app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            "18011",
        ],
        cwd=str(PROJECT_ROOT),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )

    try:
        base = "http://127.0.0.1:18011/api/v1"
        ready = False
        for _ in range(30):
            try:
                r = httpx.get(f"{base}/health", timeout=2.0)
                if r.status_code == 200:
                    ready = True
                    break
            except Exception:
                time.sleep(0.4)

        if not ready:
            print("ERROR: Uvicorn server did not become ready in time.", file=sys.stderr)
            return 1

        with httpx.Client(timeout=45.0) as client:
            health = client.get(f"{base}/health").json()
            assert health["status"] == "ok" and health["database_connected"] is True
            print("HEALTH:", health["status"], "db:", health["database_connected"])

            geo = client.get(f"{base}/geo/search", params={"q": "Coimbatore, Tamil Nadu"}).json()
            assert len(geo["results"]) >= 1
            print("GEO_SEARCH_RESULTS:", len(geo["results"]), geo["results"][0]["display_name"][:60])

            haz = client.get(f"{base}/hazards/india", params={"lat": 11.0168, "lon": 76.9558}).json()
            print("INDIA_HAZARDS:", haz["total_active_alerts"], "nearby:", len(haz["nearby_alerts"]))

            reg_resp = client.post(
                f"{base}/auth/register",
                json={
                    "email": "e2e_farmer@example.com",
                    "full_name": "E2E Farmer",
                    "preferred_language": "ta",
                    "password": "StrongPassword123",
                },
            )
            assert reg_resp.status_code == 201
            token = reg_resp.json()["access_token"]

            field_resp = client.post(
                f"{base}/fields",
                headers={"Authorization": f"Bearer {token}"},
                json={
                    "name": "Coimbatore Test Plot",
                    "crop_type": "Rice",
                    "season": "Kharif",
                    "state": "Tamil Nadu",
                    "district": "Coimbatore",
                    "geometry": {
                        "type": "Polygon",
                        "coordinates": [
                            [
                                [76.9525, 11.0145],
                                [76.9565, 11.0145],
                                [76.9565, 11.0185],
                                [76.9525, 11.0185],
                                [76.9525, 11.0145],
                            ]
                        ],
                    },
                },
            )
            assert field_resp.status_code == 201
            field = field_resp.json()
            print("SAVED_FIELD:", field["id"], field["area_hectares"], "ha")

            intel_resp = client.get(
                f"{base}/fields/{field['id']}/intelligence",
                headers={"Authorization": f"Bearer {token}"},
            )
            assert intel_resp.status_code == 200
            intel = intel_resp.json()
            assert intel["weather"]["available"] is True
            assert intel["satellite_availability"]["available"] is True
            print(
                "INTELLIGENCE:",
                "weather_ok=", intel["weather"]["available"],
                "era5_ok=", intel["climate_history"]["era5_archive"]["available"],
                "power_ok=", intel["climate_history"]["nasa_power"]["available"],
                "soil_ok=", intel["soil"]["available"],
                "sat_scenes=", intel["satellite_availability"].get("scene_count"),
                "hazards_ok=", intel["hazards"]["available"],
            )
        return 0
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)
        if proc.stdout:
            proc.stdout.close()
        _cleanup_dir(tmpdir)


if __name__ == "__main__":
    raise SystemExit(main())
