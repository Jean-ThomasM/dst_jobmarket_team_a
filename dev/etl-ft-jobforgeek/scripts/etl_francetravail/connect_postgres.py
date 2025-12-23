# scripts/connect_postgres.py
from sqlalchemy import create_engine, text
from dataclasses import dataclass
import os
from dotenv import load_dotenv

load_dotenv()

@dataclass
class PgConfig:
    host: str
    port: int
    db: str
    user: str
    password: str

    @property
    def url(self):
        return f"postgresql+psycopg2://{self.user}:{self.password}@{self.host}:{self.port}/{self.db}"

def get_pg_config() -> PgConfig:
    return PgConfig(
        # défaut sur le nom du Service K8s
        host=os.getenv("PG_HOST", "service-postgres"),
        port=int(os.getenv("PG_PORT", "5432")),
        db=os.getenv("PG_DB", "db_jobforgeek"),
        user=os.getenv("PG_USER", "postgres"),
        password=os.getenv("PG_PASSWORD", "PostgresPassword123"),
    )

def get_pg_engine() -> any:
    cfg = get_pg_config()
    engine = create_engine(cfg.url, pool_pre_ping=True, future=True)
    return engine
