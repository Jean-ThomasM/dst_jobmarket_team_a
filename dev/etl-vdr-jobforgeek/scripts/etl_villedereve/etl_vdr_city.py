import os
import json
import re
import psycopg
from decimal import Decimal, InvalidOperation
import my_minio

USER   = os.getenv("JOBUSER")
PWD    = os.getenv("JOBUSER_PASSWORD")
DB     = os.getenv("POSTGRES_DB")
HOST   = os.getenv("PGHOST", "service-postgres.namespace-jobforgeek.svc.cluster.local")
PORT   = int(os.getenv("PGPORT", "5432"))
DSN    = f"postgresql://{USER}:{PWD}@{HOST}:{PORT}/{DB}"
BUCKET = "raw-villedereve"

def to_num(value):
   """
   Convert a given value into a Decimal number.
   Returns None if the value is empty or cannot be converted.
   This ensures that non-numeric or missing fields in the JSON data
   do not break the ETL process.
   """
   if value is None or value == "":
      return None
   try:
      return Decimal(str(value))
   except (InvalidOperation, ValueError):
      return None

def extract_insee_city_and_year(filename: str):
   """
   Extract the INSEE code, city name, and year from a given filename.

   Expected filename format:
       commune_<INSEE>-<city>_<year>_<date>.json

   Example:
       commune_26362-valence_2024_20240220.json
       -> INSEE=26362, city='valence', year=2024

   Raises:
       ValueError: if the filename does not match the expected pattern.
   """
   insee = None
   city  = None
   year  = None
   x = re.search(r"commune_(\d{5,})\-([^_]*)_(\d{4})_(.*)\.json$", filename)

   if not x:
      raise ValueError(f"Cannot extract INSEE/city/year from: {filename}")

   if len(x.groups()) == 4:
      insee = x.group(1)
      city  = x.group(2)
      year  = x.group(3)

   if not insee or not year or not city:
      raise ValueError(f"Cannot extract INSEE/city/year from: {filename}")

   return insee, city, int(year)

def insert_categories(cur, categories):
   """
   Insert a list of score categories into the 'CategorieNote' table.
   - Removes duplicates and trims whitespace.
   - Uses 'ON CONFLICT DO NOTHING' to prevent duplicate insertions.
   """
   if not categories:
      return

   # Uniq list
   cats = [c.strip() for c in categories if isinstance(c, str) and c.strip()]
   if not cats:
      return
   cats = list(dict.fromkeys(cats))

   # Building VALUES (%s),(%s),...
   placeholders = ",".join(["(%s)"] * len(cats))
   sql = f'INSERT INTO "CategorieNote"("nom") VALUES {placeholders} ON CONFLICT("nom") DO NOTHING'
   cur.execute(sql, cats)

def upsert_scoreville(cur, rows, batch_size=500):
   """
   Perform batch upsert operations into the 'ScoreVille' table.

   Each record represents the scores of a specific city and category for a given year.

   Parameters:
       cur (psycopg.Cursor): Active database cursor.
       rows (list): List of tuples:
           (idVille, idCategorieNote, annee, note_nationale, note_similaire, note_locale, note_globale)
       batch_size (int): Number of records processed per batch (default: 500).

   The function:
   - Inserts multiple rows per batch.
   - Updates existing rows on conflict using the composite key ("idVille","idCategorieNote","annee").
   """
   if not rows:
      return

   for i in range(0, len(rows), batch_size):
      chunk = rows[i : i + batch_size]
      # 7 cols per line
      ph = ",".join(["(%s,%s,%s,%s,%s,%s,%s)"] * len(chunk))
      flat_params = [v for row in chunk for v in row]
      sql = f'''
         INSERT INTO "ScoreVille"
            ("idVille","idCategorieNote","annee",
            "note_nationale","note_similaire","note_locale","note_globale")
         VALUES {ph}
         ON CONFLICT ("idVille","idCategorieNote","annee") DO UPDATE SET
            "note_nationale" = EXCLUDED."note_nationale",
            "note_similaire" = EXCLUDED."note_similaire",
            "note_locale"    = EXCLUDED."note_locale",
            "note_globale"   = EXCLUDED."note_globale"
      '''
      cur.execute(sql, flat_params)

def push_scores_to_db(json_data, insee, year):
   """
   Parse and push score data for a specific city and year into the database.

   Steps:
   1. Retrieve the city ID ('idVille') using the INSEE code.
   2. Insert or update score categories ('CategorieNote').
   3. Map category names to their IDs.
   4. Prepare score rows and upsert them into 'ScoreVille'.

   Parameters:
       json_data (dict): Parsed JSON data for the city.
       insee (str): INSEE code identifying the city.
       year (int): Year associated with the score data.

   Prints:
       A success message with the number of loaded scores.
   """
   scores = json_data.get("scores", [])
   if not isinstance(scores, list) or not scores:
      print("[WARN] No 'scores' table found in JSON — nothing to push.")
      return

   # Connect to DB (psycopg)
   with psycopg.connect(DSN) as conn:
      with conn.cursor() as cur:
         # Get idVille according INSEE code
         cur.execute('SELECT "idVille" FROM "Ville" WHERE "codeINSEE" = %s', (insee,))
         row = cur.fetchone()
         if not row:
            raise RuntimeError(f"[ERROR] City with codeINSEE={insee} not found.")
         id_ville = row[0]

         # Update Categories Upsert
         insert_categories(cur, [item.get("t") for item in scores])

         # Map name -> idCategorieNote
         names = [item.get("t") for item in scores if isinstance(item.get("t"), str)]
         if names:
            # DISTINCT on Python side
            names = list(dict.fromkeys([n.strip() for n in names if n and n.strip()]))
            placeholders = ",".join(["%s"] * len(names))
            cur.execute(
               f'SELECT "idCategorieNote","nom" FROM "CategorieNote" WHERE "nom" IN ({placeholders})',
               names,
            )
            name_to_id = {name: cid for (cid, name) in cur.fetchall()}
         else:
            name_to_id = {}

         # Prepare ScoreVille upserts 
         rows = []
         for item in scores:
            nom = item.get("t")
            if not nom:
               continue
            cid = name_to_id.get(nom.strip())
            if not cid:
               cur.execute(
                  'SELECT "idCategorieNote" FROM "CategorieNote" WHERE "nom"=%s',
                  (nom,),
               )
               r = cur.fetchone()
               if not r:
                  cur.execute(
                     'INSERT INTO "CategorieNote"("nom") VALUES (%s) '
                     'ON CONFLICT("nom") DO NOTHING RETURNING "idCategorieNote"',
                     (nom,),
                  )
                  r = cur.fetchone()
                  if not r:
                     cur.execute(
                        'SELECT "idCategorieNote" FROM "CategorieNote" WHERE "nom"=%s',
                        (nom,),
                     )
                     r = cur.fetchone()
                     if not r:
                        continue
               cid = r[0]
               name_to_id[nom.strip()] = cid

            sc = (item.get("sc") or {})
            n_vp = to_num(((sc.get("n") or {}).get("vp")))
            s_vp = to_num(((sc.get("s") or {}).get("vp")))
            l_vp = to_num(((sc.get("l") or {}).get("vp")))
            g_vp = to_num(((sc.get("g") or {}).get("vp")))

            rows.append((id_ville, cid, year, n_vp, s_vp, l_vp, g_vp))

         upsert_scoreville(cur, rows)

      print(f"[OK] {len(rows)} score(s) loaded for INSEE={insee}, année={year}")

def safe_json_loads(raw: str, filename: str):
   """
   Safely parse JSON content.

   - If content is empty or None -> log a warning and return None.
   - If JSON is invalid -> log an error with a short preview and return None.
   """
   if raw is None:
      print(f"[ERROR] MinIO returned None for file {filename} — skipping.")
      return None

   raw_stripped = raw.strip()
   if not raw_stripped:
      print(f"[WARN] File {filename} is empty — skipping.")
      return None

   try:
      return json.loads(raw_stripped)
   except json.JSONDecodeError as e:
      preview = raw_stripped[:200].replace("\n", "\\n")
      print(f"[ERROR] Invalid JSON in {filename}: {e}. Preview: {preview}...")
      return None


def main():
   """
   Main entry point for the ETL process.

   The workflow:
   1. Retrieve the list of available JSON files in the 'data/city/' folder of the MinIO bucket.
   2. For each file:
      - Extract INSEE code, city name, and year.
      - Load the JSON content from MinIO.
      - Push score data into the Postgres database.
      - Move the processed file to the archive folder.
   """
   # Get the list of available files in the minio bucket data/city folder
   files_list = my_minio.get_bucket_folder_list(BUCKET, "data/city/")
   for f in files_list:
      # Check that file name well set.
      filename = f.get("name")
      if not filename:
         print("[WARN] Skipping entry without 'name' key in files_list:", f)
         continue

      # Get year from filename
      try:
         insee, city, year = extract_insee_city_and_year(filename)
      except ValueError as e:
         print(f"[WARN] {e} — file skipped.")
         continue
      print(f"INSEE: {insee}")
      print(f"CITY: {city}")
      print(f"YEAR: {year}")

      # Read file from MinIO
      try:
         raw = my_minio.load_file(BUCKET, filename)
      except Exception as e:
         print(f"[ERROR] Failed to load file {filename} from MinIO: {e} — skipping.")
         continue

      # Load json data from file
      json_data = safe_json_loads(raw, filename)
      if json_data is None:
         # JSON not well loaded: nothing to push
         continue
      
      # Ingest to DB
      try: 
         print(f"Ingest scores for {insee}, {year} in database...")
         push_scores_to_db(json_data, insee, year)
      except Exception as e:
         print(f"[ERROR] Failed to push scores for INSEE={insee}, year={year}, file={filename}: {e}")
         continue

      # Move to archive
      try:
         my_minio.move_to_archive(BUCKET, filename)
      except Exception as e:
         print(f"[WARN] Could not move {filename} to archive: {e}")


if __name__ == "__main__":
   main()