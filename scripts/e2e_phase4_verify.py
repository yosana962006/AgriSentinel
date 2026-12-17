"""Live end-to-end verification for Phase 4 Sentinel-2 crop health extraction and caching."""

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
    for _ in range(10):
        try:
            if path.exists():
                shutil.rmtree(path)
            return
        except PermissionError:
            time.sleep(0.3)
    shutil.rmtree(path, ignore_errors=True)


def main() -> int:
    tmpdir = Path(tempfile.mkdtemp(prefix="agrisentinel_p4_"))
    db_path = tmpdir / "e2e_p4.db"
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
            "18012",
        ],
        cwd=str(PROJECT_ROOT),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )

    try:
        base = "http://127.0.0.1:18012/api/v1"
        ready = False
        for _ in range(30):
            try:
                if httpx.get(f"{base}/health", timeout=2.0).status_code == 200:
                    ready = True
                    break
            except Exception:
                time.sleep(0.4)
        if not ready:
            print("ERROR: Uvicorn server failed to start.", file=sys.stderr)
            return 1

        with httpx.Client(timeout=90.0) as client:
            token = client.post(
                f"{base}/auth/register",
                json={
                    "email": "p4_farmer@example.com",
                    "full_name": "Phase4 Farmer",
                    "preferred_language": "ta",
                    "password": "StrongPassword123",
                },
            ).json()["access_token"]

            field = client.post(
                f"{base}/fields",
                headers={"Authorization": f"Bearer {token}"},
                json={
                    "name": "Coimbatore Sentinel Parcel",
                    "crop_type": "Rice",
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
            ).json()

            resp1 = client.get(
                f"{base}/fields/{field['id']}/crop-health",
                params={"max_scenes": 3},
                headers={"Authorization": f"Bearer {token}"},
            )
            assert resp1.status_code == 200
            data1 = resp1.json()
            print(
                "FIRST_SYNC:",
                "newly_extracted=", data1["sync_stats"]["newly_extracted_scenes"],
                "total=", data1["sync_stats"]["total_scenes_in_window"],
                "trend_status=", data1["trend_and_anomaly"]["status"],
            )
            if data1["latest_usable_observation"]:
                lat_obs = data1["latest_usable_observation"]
                print(
                    "LATEST_OBS:",
                    lat_obs["scene_id"],
                    lat_obs["acquisition_date"],
                    "ndvi=", lat_obs["indices"]["ndvi"]["mean"],
                    "ndmi=", lat_obs["indices"]["ndmi"]["mean"],
                    "ndre=", lat_obs["indices"]["ndre"]["mean"],
                    "ndwi=", lat_obs["indices"]["ndwi"]["mean"],
                    "quality=", lat_obs["quality"]["evidence_quality_score"],
                )

            # Second call should reuse FieldMemoryRecord cache
            resp2 = client.get(
                f"{base}/fields/{field['id']}/crop-health",
                params={"max_scenes": 3},
                headers={"Authorization": f"Bearer {token}"},
            )
            assert resp2.status_code == 200
            data2 = resp2.json()
            assert data2["sync_stats"]["newly_extracted_scenes"] == 0
            print("CACHE_REUSE_OK: newly_extracted=", data2["sync_stats"]["newly_extracted_scenes"])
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
