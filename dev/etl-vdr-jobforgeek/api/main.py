from fastapi import FastAPI
import subprocess
from pathlib import Path

api = FastAPI(
    title="JobForGeek API - ETL VILLE DE REVE",
    description="API pour executer les scripts dans le contener etl-vdr-jobforgeek"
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
        'message': 'JobForGeek API - ETL VILLE DE REVE is alive '
        }


@api.post("/test-run-script")
def test_api():
    return run_script("test/test-run-script.py")


@api.post("/run-etl-villedereve")
def run_etl_villedereve():
    return run_script("etl_villedereve/etl_vdr.py")


@api.post("/run-etl-villedereve-city-score")
def run_etl_villedereve_city_score():
    return run_script("etl_villedereve/etl_vdr_city.py")
    
