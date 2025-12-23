from fastapi import FastAPI
import subprocess
from pathlib import Path

api = FastAPI(
    title="JobForGeek API - INGEST FRANCE TRAVAIL",
    description="API pour executer les scripts dans le contener ingest-ft-jobforgeek"
)

# Répertoire de base dans le container
BASE_DIR = Path(__file__).parent.parent  # /app

def run_script(relative_path):
    script_path = BASE_DIR / "scripts" / relative_path
    if not script_path.exists():
        return {"error": f"Script {script_path} not found"}
    
    result = subprocess.run(
        ["python", str(script_path)],
        capture_output=True,
        text=True
    )
    return {
        "stdout": result.stdout,
        "stderr": result.stderr,
        "returncode": result.returncode
    }


@api.post("/health-api")
def health_api():
    return {
        'message': 'JobForGeek API - INGEST FRANCE TRAVAIL is alive '
        }


@api.post("/test-run-script")
def test_api():
    return run_script("test/test-run-script.py")


@api.post("/run-ingest-francetravail")
def run_ingest_francetravail():
    return run_script("ingest_francetravail/scrape_france_travail.py")


@api.post("/run-ingest-francetravail-range")
def run_ingest_francetravail_range():
    return run_script("ingest_francetravail/scrape_france_travail_range.py")
