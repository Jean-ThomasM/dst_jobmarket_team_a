from __future__ import annotations

import argparse
import os
from collections import Counter, defaultdict
from typing import Any, Dict, Iterable

from dotenv import load_dotenv
import psycopg2
import psycopg2.extras


def load_pg_dsn() -> Dict[str, Any]:
    """Charge la configuration Postgres via les variables d'environnement."""
    return {
        "host": os.getenv("PG_HOST", "service-postgres"),
        "port": int(os.getenv("PG_PORT", "5432")),
        "dbname": os.getenv("PG_DB", "db_jobforgeek"),
        "user": os.getenv("PG_USER", "jobuser"),
        "password": os.getenv("PG_PASSWORD", "JobuserPassword123"),
    }


def iter_payloads(
    schema: str,
    table: str,
    limit: int | None,
) -> Iterable[Dict[str, Any]]:
    """Génère les payloads JSONB depuis Postgres."""
    dsn = load_pg_dsn()
    query = f"SELECT payload FROM {schema}.{table}"
    if limit:
        query += " LIMIT %s"

    with psycopg2.connect(**dsn) as conn:
        with conn.cursor(name="payload_cursor") as cur:
            if limit:
                cur.execute(query, (limit,))
            else:
                cur.execute(query)
            for row in cur:
                yield row[0]


def walk(value: Any, prefix: str, counts, non_null, types) -> None:
    """Parcourt récursivement un objet JSON et enregistre toutes les clés."""
    if isinstance(value, dict):
        for key, child in value.items():
            new_path = f"{prefix}.{key}" if prefix else key
            counts[new_path] += 1
            if child is not None:
                non_null[new_path] += 1
            types[new_path][classify(child)] += 1
            walk(child, new_path, counts, non_null, types)
    elif isinstance(value, list):
        for child in value:
            walk(child, prefix, counts, non_null, types)


def classify(value: Any) -> str:
    """Renvoie un type lisible pour la valeur JSON."""
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, (int, float)):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, dict):
        return "object"
    if isinstance(value, list):
        return "array"
    return type(value).__name__


def main() -> None:
    load_dotenv()

    parser = argparse.ArgumentParser(
        description="Liste toutes les clés présentes dans ft.ft_bronze (ou table custom)."
    )
    parser.add_argument("--schema", default=os.getenv("PG_SCHEMA", "ft"))
    parser.add_argument("--table", default=os.getenv("PG_TABLE_RAW", "ft_bronze"))
    parser.add_argument(
        "--limit", type=int, default=None, help="Limite d'objets à scanner (debug)."
    )
    args = parser.parse_args()

    counts: Counter[str] = Counter()
    non_null: Counter[str] = Counter()
    types: dict[str, Counter[str]] = defaultdict(Counter)
    total_rows = 0

    for payload in iter_payloads(args.schema, args.table, args.limit):
        total_rows += 1
        if isinstance(payload, dict):
            walk(payload, "", counts, non_null, types)
        else:
            # jsonb peut revenir sous forme de str (peu probable, mais on log)
            types["__invalid_payload__"][type(payload).__name__] += 1

    print(f"Documents scannés : {total_rows}")
    print(f"Nombre de clés découvertes : {len(counts)}\n")

    header = f"{'clé':60} {'occurrences':>12} {'non_null':>10} types"
    print(header)
    print("-" * len(header))
    for key in sorted(counts):
        type_stats = ", ".join(
            f"{t}:{c}" for t, c in sorted(types[key].items(), key=lambda kv: (-kv[1], kv[0]))
        )
        print(
            f"{key:60} {counts[key]:12d} {non_null.get(key, 0):10d} {type_stats}"
        )


if __name__ == "__main__":
    main()
