# etl_vdr.py
import os
import json
import psycopg
from typing import Iterable, Any
import my_minio
import re

USER   = os.getenv("JOBUSER")
PWD    = os.getenv("JOBUSER_PASSWORD")
DB     = os.getenv("POSTGRES_DB")
HOST   = os.getenv("PGHOST", "service-postgres.namespace-jobforgeek.svc.cluster.local")
PORT   = int(os.getenv("PGPORT", "5432"))
DSN    = f"postgresql://{USER}:{PWD}@{HOST}:{PORT}/{DB}"
BUCKET = "raw-villedereve"

DDL        = r"""
CREATE TEMP TABLE IF NOT EXISTS stg_commune_json(
  doc         jsonb,
  batch_year  int,
  ingested_at timestamptz default now()
);
"""

def extract_year(filename: str):
    """
    Extract the year from the file name.
    Return the year as int if found, else return -1.
    Expected pattern: *_YYYY.json
    """
    if not isinstance(filename, str):
        return -1

    match = re.search(r"(.*)_(\d{4})\.json$", filename)
    if match is None:
        return -1

    # match.groups() should contain 2 items (prefix, year)
    groups = match.groups()
    if len(groups) != 2:
        return -1

    year_str = groups[1]

    # Last safety check: ensure year_str is digits
    if not year_str.isdigit():
        return -1

    return int(year_str)

def iter_json_records(json_data) -> Iterable[Any]:
   data = json.loads(json_data)
   if isinstance(data, list):
      for obj in data:
            yield obj
   else:
      yield data

def split_sql(sql: str):
    """Split on ';' and take into account the one between simple or double quotes.."""
    parts, buf, in_s, in_d = [], [], False, False
    for ch in sql:
        if ch == "'" and not in_d:
            in_s = not in_s
        elif ch == '"' and not in_s:
            in_d = not in_d
        if ch == ';' and not in_s and not in_d:
            parts.append(''.join(buf).strip())
            buf = []
        else:
            buf.append(ch)
    tail = ''.join(buf).strip()
    if tail:
        parts.append(tail)
    return [p for p in parts if p]

def run_sql_script(cur, sql):
    for i, stmt in enumerate(split_sql(sql), 1):
        try:
            # ignore les pures lignes de commentaire
            if re.fullmatch(r"(--.*|\s+)+", stmt):
                continue
            print(f"[{i}] {stmt[:120].replace('\\n',' ')}...")
            cur.execute(stmt)
        except Exception as e:
            print(f"\n[ERROR] on statement #{i} :\n{stmt}\n")
            raise

def minio_to_db(cur, json_data : str, year : int):
    """
    Ingest JSON records into the TEMP staging table stg_commune_json
    for the given year, using an existing cursor.
    """
    # Create TEMP table if it doesn't already exist
    cur.execute(DDL)

    # Clean staging for the year
    cur.execute("DELETE FROM stg_commune_json WHERE batch_year = %s;", (year,))

    with cur.copy("COPY stg_commune_json (doc, batch_year) FROM STDIN") as cp:
        for obj in iter_json_records(json_data):
            cp.write_row((json.dumps(obj), year,))

    print("Ingestion JSON OK.")


def merge_data(cur, year: int):
    """
    Run the SQL merge for a given year using the existing cursor.
    Assumes that stg_commune_json is already populated in this connection.
    """
    sql_file = os.path.join(os.path.dirname(__file__), "merge_communes_json.sql")

    with open(sql_file, "r", encoding="utf-8") as f:
        sql_merge = f.read()

    BATCH = 5000

    # Get connection from cursor
    conn = cur.connection

    # Set the year
    cur.execute("SELECT set_config('app.year', %s, true)", (str(year),))

    # Execute merge script (staging -> tables)             
    run_sql_script(cur, sql_merge)

    cur.execute("SELECT COALESCE(MAX(rn), 0) FROM t_var_src_num")
    max_rn = cur.fetchone()[0]

    start = 1
    while start <= max_rn:
        end = start + BATCH - 1
        cur.execute(
            """
            INSERT INTO public."Variable"(
            "idVille", annee, population, densite, "idGrilleDensite",
            "idNiveauEquipService", "tailleUniteUrbaine", "typeUniteUrbaine", "statutUniteUrbaine"
            )
            SELECT
            idVille, annee, population, densite, idGrille,
            NULL, NULL, NULL, NULL
            FROM t_var_src_num
            WHERE rn BETWEEN %s AND %s
            ON CONFLICT ("idVille", annee) DO UPDATE
            SET population = EXCLUDED.population,
                densite    = EXCLUDED.densite,
                "idGrilleDensite" = COALESCE(EXCLUDED."idGrilleDensite",
                                                public."Variable"."idGrilleDensite");
            """,
            (start, end),
        )
        conn.commit()
        start = end + 1
    print("merge OK.")


def main():
    # Get the list of available files in the minio bucket data folder
    files_list = my_minio.get_bucket_folder_list(BUCKET, "data/")

    # Create single DB connection
    with psycopg.connect(DSN) as conn:
        with conn:
            with conn.cursor() as cur:  
                for f in files_list:
                    # Get year from filename
                    year = extract_year(f["name"])
                    if year != -1:
                        print(f"YEAR: {year}")
                        
                        # Load json data from file
                        json_data = my_minio.load_file(BUCKET, f["name"])
                        
                        # Ingest to DB
                        print(f"Ingest file {f["name"]} in database...")
                        minio_to_db(cur, json_data, year)
                        
                        # Merge
                        merge_data(cur, year)
                        
                        # Archive
                        my_minio.move_to_archive(BUCKET, f["name"])


def test():
   files = my_minio.get_bucket_files_list(BUCKET)
   for f in files:
      print(f["name"])

   print("==================================")
   res = my_minio.get_bucket_folder_list(BUCKET, "tutu/")
   for f in res:
      print(f["name"])

   print("==================================")
   print(extract_year("data/communes_france_avec_polygon_2023.json"))
   #print("==================================")
   #data = my_minio.load_file(BUCKET, "data/communes_france_avec_polygon_2022.json")
   #print(data)

   r = my_minio.move_to_archive(BUCKET, "data/communes_france_avec_polygon_2022.json")
   print(r)



if __name__ == "__main__":
   main()
   #my_minio.move_to_data(BUCKET, "archive/communes_france_avec_polygon_2022.json")
   #my_minio.move_to_data(BUCKET, "archive/communes_france_avec_polygon_2023.json")
   #my_minio.move_to_data(BUCKET, "archive/communes_france_avec_polygon_2024.json")
   #my_minio.move_to_data(BUCKET, "archive/communes_france_avec_polygon_2025.json")
   #test()
