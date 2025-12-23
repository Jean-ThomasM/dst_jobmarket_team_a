from fastapi import FastAPI
import subprocess
from pathlib import Path
from typing import Optional

api = FastAPI(
    title="JobForGeek API - INGEST VILLE DE REVE",
    description="API pour executer les scripts dans le contener ingest-vdr-jobforgeek"
)

# Répertoire de base dans le container
BASE_DIR = Path(__file__).parent.parent  # /app

def run_script(relative_path: str, args: Optional[list[str]] = None):
    script_path = BASE_DIR / "scripts" / relative_path
    if not script_path.exists():
        return {"error": f"Script {script_path} not found"}
    
    cmd = ["python", str(script_path)]
    if args:
        cmd.extend(args)

    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True
    )

    return {
        "cmd": cmd,
        "stdout": result.stdout,
        "stderr": result.stderr,
        "returncode": result.returncode
    }

@api.post("/health-api")
def health_api():
    return {
        'message': 'JobForGeek API - INGEST VILLE DE REVE is alive '
        }

@api.post("/run-ingest-villedereve")
def run_ingest_villedereve():
    return run_script("ingest_villedereve/ingest_vdr.py")

@api.post("/run-ingest-villedereve-city")
def run_ingest_villedereve_city():
    return run_script("ingest_villedereve/ingest_vdr_city.py")

