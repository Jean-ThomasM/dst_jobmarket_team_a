from __future__ import annotations

from dotenv import load_dotenv
import os
import json
from dataclasses import dataclass
from typing import Optional, Tuple

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

# Ensure we can import connect_minio from sibling directory "etl_francetravail"
import sys
from pathlib import Path
_THIS_DIR = Path(__file__).resolve().parent
_ETL_DIR = _THIS_DIR.parent / "etl_francetravail"
if _ETL_DIR.exists():
    sys.path.insert(0, str(_ETL_DIR))
from connect_minio import MinioLink


# ----------------------------
# Config Postgres
# ----------------------------
@dataclass
class PgConfig:
    host: str
    port: int
    db: str
    user: str
    password: str
    schema: str
    table_bronze: str

    @property
    def url(self) -> str:
        return f"postgresql+psycopg2://{self.user}:{self.password}@{self.host}:{self.port}/{self.db}"


def load_pg_config() -> PgConfig:
    """Charge la configuration Postgres depuis les variables d'environnement."""
    return PgConfig(
        # défaut sur le nom du Service K8s
        host=os.getenv("PG_HOST", "service-postgres"),
        port=int(os.getenv("PG_PORT", "5432")),
        db=os.getenv("PG_DB", "db_jobforgeek"),
        user=os.getenv("PG_USER", "postgres"),
        password=os.getenv("PG_PASSWORD", "PostgresPassword123"),
        schema=os.getenv("PG_SCHEMA", "ft"),
        table_bronze=os.getenv("PG_TABLE_RAW", "ft_bronze"),
    )


def get_engine(pg: PgConfig) -> Engine:
    """Crée un moteur SQLAlchemy connecté à Postgres."""
    return create_engine(pg.url, pool_pre_ping=True, future=True)


# ----------------------------
# Postgres helpers
# ----------------------------

def truncate_bronze_table(engine: Engine, pg: PgConfig) -> None:
    """Vide complètement la table bronze avant un nouvel import."""
    sql = text(f"TRUNCATE TABLE {pg.schema}.{pg.table_bronze};")
    with engine.begin() as conn:
        conn.execute(sql)
def ensure_table(engine: Engine, pg: PgConfig) -> None:
    """Crée le schéma et la table bronze si inexistants."""
    ddl_schema = text(f"CREATE SCHEMA IF NOT EXISTS {pg.schema};")
    ddl_table = text(f"""
        CREATE TABLE IF NOT EXISTS {pg.schema}.{pg.table_bronze} (
          object_name  TEXT PRIMARY KEY,
          run_id       TEXT NOT NULL,
          rome         TEXT NULL,
          dept         TEXT NULL,
          city         TEXT NULL,
          payload      JSONB NOT NULL,
          inserted_at  TIMESTAMPTZ DEFAULT now()
        );
    """)
    ddl_idx = text(f"""
        CREATE INDEX IF NOT EXISTS idx_{pg.table_bronze}_runid
        ON {pg.schema}.{pg.table_bronze}(run_id);
    """)
    with engine.begin() as conn:
        conn.execute(ddl_schema)
        conn.execute(ddl_table)
        conn.execute(ddl_idx)


def insert_bronze(engine: Engine, pg: PgConfig, object_name: str, run_id: str,
                  rome: Optional[str], dept: Optional[str], city: Optional[str],
                  payload: dict) -> int:
    """Insère un JSON dans la table bronze (idempotent)."""
    sql = text(f"""
        INSERT INTO {pg.schema}.{pg.table_bronze}
            (object_name, run_id, rome, dept, city, payload)
        VALUES
            (:object_name, :run_id, :rome, :dept, :city, CAST(:payload AS JSONB))
        ON CONFLICT (object_name) DO NOTHING;
    """)
    with engine.begin() as conn:
        res = conn.execute(sql, {
            "object_name": object_name,
            "run_id": run_id,
            "rome": rome,
            "dept": dept,
            "city": city,
            "payload": json.dumps(payload, ensure_ascii=False),
        })
        try:
            return int(res.rowcount or 0)
        except Exception:
            return 0


# ----------------------------
# Parsing helpers
# ----------------------------
def parse_object_name(object_name: str) -> Tuple[str, Optional[str], Optional[str], Optional[str]]:
    """
    Parse un nom d’objet du type :
    '<run_id>__offres_{rome}_{dept}.json'
    ou '<run_id>__offres_{rome}_{dept}_{city}.json'
    → renvoie (run_id, rome, dept, city)
    """
    try:
        run_part, file_part = object_name.split("__", 1)
    except ValueError:
        return ("", None, None, None)
    name = file_part.replace(".json", "")
    parts = name.split("_")
    if len(parts) >= 3 and parts[0] == "offres":
        rome = parts[1]
        dept = parts[2]
        city = parts[3] if len(parts) >= 4 else None
        return (run_part, rome, dept, city)
    return (run_part, None, None, None)


# ----------------------------
# Main ETL
# ----------------------------
def main():
    load_dotenv()

    # --- Connexion au stockage (agnostique)
    storage_raw = MinioLink.from_env("MINIO_BUCKET_RAW")
    storage_done = MinioLink.from_env("MINIO_BUCKET_DONE")
    storage_raw.connect()
    storage_done.connect()

    # --- Connexion à Postgres
    pg = load_pg_config()
    engine = get_engine(pg)
    ensure_table(engine, pg)

    # --- Reset bronze pour un import propre (pas d'historique ici)
    truncate_bronze_table(engine, pg)

    # --- Run ciblé (optionnel)
    run_id_filter = (os.getenv("FT_RUN_ID") or "").strip() or None
    prefix = f"{run_id_filter}__" if run_id_filter else None

    imported = moved = failed = 0

    for object_name in storage_raw.list_objects_bucket(prefix=prefix):
        try:
            # 1. Extraction du nom d’objet
            run_id, rome, dept, city = parse_object_name(object_name)

            # 2. Lecture du JSON
            payload = storage_raw.get_data_bucket(object_name)

            # 3. Insertion en base bronze
            _ = insert_bronze(engine, pg, object_name, run_id, rome, dept, city, payload)
            imported += 1

            # 4. Déplacement vers le bucket DONE
            storage_raw.move_object(
                src_key=object_name,
                dst_bucket=os.getenv("MINIO_BUCKET_DONE", "done-francetravail"),
                dst_key=object_name,
            )
            moved += 1

        except Exception as e:
            failed += 1
            print(f"[ERREUR] {object_name}: {e}")

    print(f"\nRésumé import RAW bucket → Bronze → DONE:")
    print(f"- objets traités  : {imported + failed}")
    print(f"- import OK (+/dup): {imported}")
    print(f"- déplacés vers DONE: {moved}")
    print(f"- erreurs          : {failed}")


if __name__ == "__main__":
    main()
