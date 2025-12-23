from fastapi import FastAPI
import subprocess
from pathlib import Path

api = FastAPI(
    title="JobForGeek API - ETL FRANCE TRAVAIL",
    description="API pour executer les scripts dans le contener etl-ft-jobforgeek"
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
        'message': 'JobForGeek API - ETL FRANCE TRAVAIL is alive '
        }


@api.post("/test-run-script")
def test_api():
    return run_script("test/test-run-script.py")


@api.post("/run-etl-francetravail")
def run_etl_francetravail():
    return run_script("etl_francetravail/etl_ft.py")


@api.post("/run-load-postgres-francetravail")
def run_load_postgres_francetravail():
    return run_script("load_postgres_francetravail/ingest_to_postgres.py")

@api.post("/run-remove-old-francetravail")
def run_remove_old_francetravail():
    return run_script("etl_francetravail/ft_remove_old_postgres.py")