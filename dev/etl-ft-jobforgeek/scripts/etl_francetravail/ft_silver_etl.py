from __future__ import annotations

import csv
import json
import logging
import os
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

from sqlalchemy import text

from connect_postgres import get_pg_engine

LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
logging.basicConfig(level=LOG_LEVEL, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("ft_silver_etl")

HERE = Path(__file__).resolve().parent
PROJECT_DIR = HERE.parent.parent
REF_DIR = PROJECT_DIR / "referentiels_ft"
QA_DIM_PATH = PROJECT_DIR / "qa_2" / "dim_categories_francetravail.csv"
BRONZE_SCHEMA = os.getenv("PG_SCHEMA", "ft")
BRONZE_TABLE = os.getenv("PG_TABLE_RAW", "ft_bronze")
BRONZE_FQN = f"{BRONZE_SCHEMA}.{BRONZE_TABLE}"
SILVER_SCHEMA = os.getenv("PG_SCHEMA_SILVER", "ft_silver")
SILVER_OFFERS_TABLE = f"{SILVER_SCHEMA}.silver_ft_offres"

JSON_REFERENTIALS: List[Dict[str, object]] = [
    {
        "name": "type_contrat",
        "file": "referentiel_typesContrats.json",
        "table": "ft.dim_type_contrat",
        "required_fields": ["code"],
        "columns": [
            ("code", "TEXT PRIMARY KEY"),
            ("libelle", "TEXT NOT NULL"),
        ],
    },
    {
        "name": "nature_contrat",
        "file": "referentiel_naturesContrats.json",
        "table": "ft.dim_nature_contrat",
        "required_fields": ["code"],
        "columns": [
            ("code", "TEXT PRIMARY KEY"),
            ("libelle", "TEXT NOT NULL"),
        ],
    },
    {
        "name": "secteur_activite",
        "file": "referentiel_secteursActivites.json",
        "table": "ft.dim_secteur_activite",
        "required_fields": ["code"],
        "columns": [
            ("code", "TEXT PRIMARY KEY"),
            ("libelle", "TEXT NOT NULL"),
        ],
    },
    {
        "name": "naf",
        "file": "referentiel_nafs.json",
        "table": "ft.dim_naf",
        "required_fields": ["code"],
        "columns": [
            ("code", "TEXT PRIMARY KEY"),
            ("libelle", "TEXT NOT NULL"),
        ],
    },
    {
        "name": "metier",
        "file": "referentiel_metiers.json",
        "table": "ft.dim_metier",
        "required_fields": ["code"],
        "columns": [
            ("code", "TEXT PRIMARY KEY"),
            ("libelle", "TEXT NOT NULL"),
        ],
    },
    {
        "name": "appellation",
        "file": "referentiel_appellations.json",
        "table": "ft.dim_appellation",
        "required_fields": ["code"],
        "columns": [
            ("code", "TEXT PRIMARY KEY"),
            ("libelle", "TEXT NOT NULL"),
        ],
    },
    {
        "name": "theme",
        "file": "referentiel_themes.json",
        "table": "ft.dim_theme",
        "required_fields": ["code"],
        "columns": [
            ("code", "TEXT PRIMARY KEY"),
            ("libelle", "TEXT NOT NULL"),
        ],
    },
    {
        "name": "domaine",
        "file": "referentiel_domaines.json",
        "table": "ft.dim_domaine",
        "required_fields": ["code"],
        "columns": [
            ("code", "TEXT PRIMARY KEY"),
            ("libelle", "TEXT NOT NULL"),
        ],
    },
    {
        "name": "niveau_formation",
        "file": "referentiel_niveauxFormations.json",
        "table": "ft.dim_niveau_formation",
        "required_fields": ["code"],
        "columns": [
            ("code", "TEXT PRIMARY KEY"),
            ("libelle", "TEXT NOT NULL"),
        ],
    },
    {
        "name": "pays",
        "file": "referentiel_pays.json",
        "table": "ft.dim_pays",
        "required_fields": ["code"],
        "columns": [
            ("code", "TEXT PRIMARY KEY"),
            ("libelle", "TEXT NOT NULL"),
        ],
    },
    {
        "name": "continent",
        "file": "referentiel_continents.json",
        "table": "ft.dim_continent",
        "required_fields": ["code"],
        "columns": [
            ("code", "TEXT PRIMARY KEY"),
            ("libelle", "TEXT NOT NULL"),
        ],
    },
    {
        "name": "region",
        "file": "referentiel_regions.json",
        "table": "ft.dim_region",
        "required_fields": ["code"],
        "columns": [
            ("code", "TEXT PRIMARY KEY"),
            ("libelle", "TEXT NOT NULL"),
        ],
    },
    {
        "name": "departement",
        "file": "referentiel_departements.json",
        "table": "ft.dim_departement",
        "required_fields": ["code"],
        "columns": [
            ("code", "TEXT PRIMARY KEY"),
            ("libelle", "TEXT NOT NULL"),
        ],
    },
    {
        "name": "commune",
        "file": "referentiel_communes.json",
        "table": "ft.dim_commune",
        "required_fields": ["code"],
        "columns": [
            ("code", "TEXT PRIMARY KEY"),
            ("libelle", "TEXT NOT NULL"),
            ("codePostal", "TEXT"),
            ("codeDepartement", "TEXT"),
        ],
    },
    {
        "name": "langue",
        "file": "referentiel_langues.json",
        "table": "ft.dim_langue",
        "required_fields": ["libelle"],
        "columns": [
            ("libelle", "TEXT PRIMARY KEY"),
        ],
    },
    {
        "name": "permis",
        "file": "referentiel_permis.json",
        "table": "ft.dim_permis",
        "required_fields": ["code"],
        "columns": [
            ("code", "TEXT PRIMARY KEY"),
            ("libelle", "TEXT NOT NULL"),
        ],
    },
]

CSV_DIM_TABLES: Dict[str, Dict[str, object]] = {
    "salaire_complement": {
        "table": "ft.dim_salaire_complement",
        "ddl": """
            CREATE TABLE IF NOT EXISTS ft.dim_salaire_complement (
                code TEXT PRIMARY KEY,
                libelle TEXT NOT NULL,
                description TEXT,
                nb_offres INTEGER
            );
        """,
    },
    "qualite_professionnelle": {
        "table": "ft.dim_qualite_professionnelle",
        "ddl": """
            CREATE TABLE IF NOT EXISTS ft.dim_qualite_professionnelle (
                qualite_id BIGSERIAL PRIMARY KEY,
                libelle TEXT NOT NULL,
                description TEXT,
                nb_offres INTEGER,
                lookup_key TEXT UNIQUE
            );
        """,
    },
    "competence": {
        "table": "ft.dim_competence",
        "ddl": """
            CREATE TABLE IF NOT EXISTS ft.dim_competence (
                competence_id BIGSERIAL PRIMARY KEY,
                code TEXT,
                libelle TEXT NOT NULL,
                nb_offres INTEGER,
                lookup_key TEXT UNIQUE
            );
        """,
    },
}


def load_ref_rows(file_path: Path, columns: Iterable[Tuple[str, str]], required: Iterable[str]) -> List[Dict[str, object]]:
    data = json.loads(file_path.read_text(encoding="utf-8"))
    rows: List[Dict[str, object]] = []
    for entry in data:
        skip = False
        row: Dict[str, object] = {}
        for field in required:
            value = entry.get(field)
            if isinstance(value, str):
                value = value.strip()
            if not value:
                skip = True
                break
        if skip:
            continue
        for col, _ctype in columns:
            value = entry.get(col)
            if isinstance(value, str):
                value = value.strip()
            row[col] = value
        rows.append(row)
    if not rows:
        raise ValueError(f"Référentiel vide: {file_path}")
    return rows


def load_json_referentials(conn) -> None:
    conn.execute(text("CREATE SCHEMA IF NOT EXISTS ft;"))
    for spec in JSON_REFERENTIALS:
        file_path = REF_DIR / str(spec["file"])
        if not file_path.exists():
            raise FileNotFoundError(f"Référentiel manquant: {file_path}")
        rows = load_ref_rows(file_path, spec["columns"], spec.get("required_fields", ["code"]))
        table_name = spec["table"]
        cols_sql = ", ".join(f"{col} {ctype}" for col, ctype in spec["columns"])
        conn.execute(text(f"CREATE TABLE IF NOT EXISTS {table_name} ({cols_sql});"))
        conn.execute(text(f"TRUNCATE TABLE {table_name} CASCADE;"))
        placeholders = ", ".join(f":{col}" for col, _ in spec["columns"])
        col_names = ", ".join(col for col, _ in spec["columns"])
        conn.execute(text(f"INSERT INTO {table_name} ({col_names}) VALUES ({placeholders})"), rows)
        log.info("Chargé référentiel %s (%s entrées)", spec["name"], len(rows))


def parse_csv_categories() -> Dict[str, Dict[str, Dict[str, object]]]:
    if not QA_DIM_PATH.exists():
        raise FileNotFoundError(f"Fichier CSV dim_categories introuvable: {QA_DIM_PATH}")
    data: Dict[str, Dict[str, Dict[str, object]]] = {
        "salaire_complement": {},
        "qualite_professionnelle": {},
        "competence": {},
    }
    with QA_DIM_PATH.open(encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            typ = (row.get("type") or "").strip()
            if typ not in data:
                continue
            code = (row.get("code") or "").strip()
            libelle = (row.get("libelle") or "").strip()
            description = (row.get("description") or "").strip()
            try:
                nb_offres = int(row.get("nb_offres") or 0)
            except ValueError:
                nb_offres = 0
            if typ == "salaire_complement":
                key = code or libelle.lower()
                if not key:
                    continue
                payload = data[typ].setdefault(key, {"code": code or libelle.lower(), "libelle": libelle, "description": description, "nb_offres": 0})
                payload["nb_offres"] += nb_offres
            elif typ == "qualite_professionnelle":
                if not libelle:
                    continue
                key = libelle.lower()
                payload = data[typ].setdefault(key, {"libelle": libelle, "description": description, "nb_offres": 0})
                payload["nb_offres"] += nb_offres
            elif typ == "competence":
                if not (code or libelle):
                    continue
                lookup_key = f"code::{code}" if code else f"libelle::{libelle.lower()}"
                payload = data[typ].setdefault(lookup_key, {"code": code or None, "libelle": libelle or lookup_key, "nb_offres": 0})
                payload["nb_offres"] += nb_offres
    return data


def load_csv_dimensions(conn) -> None:
    data = parse_csv_categories()
    # Salaire complement
    conn.execute(text("DROP TABLE IF EXISTS ft.dim_salaire_complement CASCADE;"))
    conn.execute(text(CSV_DIM_TABLES["salaire_complement"]["ddl"]))
    salaire_rows = [
        {
            "code": payload["code"],
            "libelle": payload["libelle"],
            "description": payload["description"] or None,
            "nb_offres": payload["nb_offres"],
        }
        for payload in data["salaire_complement"].values()
    ]
    if salaire_rows:
        conn.execute(
            text("""
                INSERT INTO ft.dim_salaire_complement (code, libelle, description, nb_offres)
                VALUES (:code, :libelle, :description, :nb_offres)
            """),
            salaire_rows,
        )
    log.info("Chargé dim_salaire_complement (%s entrées)", len(salaire_rows))

    # Qualités professionnelles
    conn.execute(text("DROP TABLE IF EXISTS ft.dim_qualite_professionnelle CASCADE;"))
    conn.execute(text(CSV_DIM_TABLES["qualite_professionnelle"]["ddl"]))
    qualite_rows = [
        {
            "libelle": payload["libelle"],
            "description": payload["description"] or None,
            "nb_offres": payload["nb_offres"],
            "lookup_key": key,
        }
        for key, payload in data["qualite_professionnelle"].items()
    ]
    if qualite_rows:
        conn.execute(
            text("""
                INSERT INTO ft.dim_qualite_professionnelle (libelle, description, nb_offres, lookup_key)
                VALUES (:libelle, :description, :nb_offres, :lookup_key)
            """),
            qualite_rows,
        )
    log.info("Chargé dim_qualite_professionnelle (%s entrées)", len(qualite_rows))

    # Compétences
    conn.execute(text("DROP TABLE IF EXISTS ft.dim_competence CASCADE;"))
    conn.execute(text(CSV_DIM_TABLES["competence"]["ddl"]))
    competence_rows = [
        {
            "code": payload["code"],
            "libelle": payload["libelle"],
            "nb_offres": payload["nb_offres"],
            "lookup_key": key,
        }
        for key, payload in data["competence"].items()
    ]
    if competence_rows:
        conn.execute(
            text("""
                INSERT INTO ft.dim_competence (code, libelle, nb_offres, lookup_key)
                VALUES (:code, :libelle, :nb_offres, :lookup_key)
            """),
            competence_rows,
        )
    log.info("Chargé dim_competence (%s entrées)", len(competence_rows))


def ensure_salary_function(conn) -> None:
    conn.execute(
        text(
            """
        CREATE OR REPLACE FUNCTION ft.parse_salary_range(libelle TEXT)
        RETURNS TABLE (salary_min NUMERIC, salary_max NUMERIC)
        LANGUAGE SQL
        AS $$
        WITH norm AS (
            SELECT lower(regexp_replace(COALESCE(libelle, ''), '\\s+', ' ', 'g')) AS txt
        ), nums AS (
            SELECT
                array_agg(match[1]) AS raw_nums,
                txt
            FROM norm, LATERAL regexp_matches(txt, '([0-9]+(?:[.,][0-9]+)?)', 'g') AS match
            GROUP BY txt
        ), nums_clean AS (
            SELECT
                ARRAY(
                    SELECT replace(n, ',', '.')::numeric FROM unnest(COALESCE(raw_nums, ARRAY[]::text[])) n
                ) AS arr,
                txt
            FROM nums
        ), trimmed AS (
            SELECT
                CASE
                    WHEN array_length(arr, 1) > 2
                         AND arr[array_length(arr, 1)] <= 24
                         AND txt LIKE '%mois%'
                        THEN arr[1:array_length(arr, 1) - 1]
                    ELSE arr
                END AS arr,
                txt
            FROM nums_clean
        ), base_vals AS (
            SELECT
                arr,
                txt,
                CASE
                    WHEN txt LIKE '%horair%' THEN 1607::numeric
                    WHEN txt LIKE '%mensuel%' OR txt LIKE '%mois%' THEN 12::numeric
                    WHEN txt LIKE '%jour%' THEN 218::numeric
                    ELSE 1::numeric
                END AS factor
            FROM trimmed
        ), picked AS (
            SELECT
                factor,
                CASE WHEN array_length(arr, 1) >= 1 THEN arr[1] END AS v1,
                CASE WHEN array_length(arr, 1) >= 2 THEN arr[2] ELSE arr[1] END AS v2
            FROM base_vals
        ), scaled AS (
            SELECT
                v1 * factor AS min_raw,
                v2 * factor AS max_raw
            FROM picked
        )
        SELECT
            CASE WHEN min_raw BETWEEN 500 AND 1000000 THEN min_raw END AS salary_min,
            CASE
                WHEN max_raw BETWEEN 500 AND 1000000 THEN max_raw
                WHEN min_raw BETWEEN 500 AND 1000000 THEN min_raw
            END AS salary_max
        FROM scaled;
        $$;
        """
        )
    )


def ensure_silver_tables(conn) -> None:
    conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {SILVER_SCHEMA};"))
    conn.execute(
        text(
            f"""
        CREATE TABLE IF NOT EXISTS {SILVER_OFFERS_TABLE} (
            offer_id TEXT PRIMARY KEY,
            run_id TEXT,
            source_file TEXT,
            departement TEXT,
            ville TEXT,
            title TEXT,
            description TEXT,
            teletravail BOOLEAN,
            date_pub_timestamp TIMESTAMPTZ,
            date_actualisation TIMESTAMPTZ,
            type_contrat_code TEXT,
            nature_contrat_code TEXT,
            rome_code TEXT,
            rome_libelle TEXT,
            appellation_libelle TEXT,
            code_naf TEXT,
            secteur_activite_code TEXT,
            workplace_label TEXT,
            postal_code TEXT,
            commune TEXT,
            code_insee TEXT,
            latitude DOUBLE PRECISION,
            longitude DOUBLE PRECISION,
            entreprise_nom TEXT,
            entreprise_description TEXT,
            entreprise_adaptee BOOLEAN,
            tranche_effectif TEXT,
            entreprise_logo TEXT,
            entreprise_url TEXT,
            duree_travail_libelle TEXT,
            duree_travail_libelle_converti TEXT,
            alternance BOOLEAN,
            accessible_th BOOLEAN,
            offres_manque_candidats BOOLEAN,
            nombre_postes INTEGER,
            experience_exige TEXT,
            experience_libelle TEXT,
            experience_commentaire TEXT,
            qualification_code TEXT,
            qualification_libelle TEXT,
            deplacement_code TEXT,
            deplacement_libelle TEXT,
            salaire_libelle TEXT,
            salaire_commentaire TEXT,
            salaire_complement1 TEXT,
            salaire_complement2 TEXT,
            salaire_min NUMERIC(12,2),
            salaire_max NUMERIC(12,2),
            origine_offre TEXT,
            url_origine TEXT,
            partenaire_count INTEGER,
            contact_nom TEXT,
            contact_telephone TEXT,
            contact_courriel TEXT,
            contact_coordonnees1 TEXT,
            contact_coordonnees2 TEXT,
            contact_coordonnees3 TEXT,
            contact_url_postulation TEXT,
            agence_courriel TEXT,
            agence_telephone TEXT,
            silver_loaded_at TIMESTAMPTZ DEFAULT now()
        );
        CREATE INDEX IF NOT EXISTS ix_silver_offres_rome ON {SILVER_OFFERS_TABLE}(rome_code);
        CREATE INDEX IF NOT EXISTS ix_silver_offres_date ON {SILVER_OFFERS_TABLE}(date_pub_timestamp DESC);
        """
        )
    )
    drop_tables = [
        f"{SILVER_SCHEMA}.silver_offre_competence",
        f"{SILVER_SCHEMA}.silver_offre_langue",
        f"{SILVER_SCHEMA}.silver_offre_permis",
        f"{SILVER_SCHEMA}.silver_offre_qualite",
        f"{SILVER_SCHEMA}.silver_offre_salaire_complement",
        f"{SILVER_SCHEMA}.silver_offre_formation",
        f"{SILVER_SCHEMA}.silver_offre_partenaire",
    ]
    for table in drop_tables:
        conn.execute(text(f"DROP TABLE IF EXISTS {table} CASCADE;"))

    child_ddls = [
        f"""
        CREATE TABLE IF NOT EXISTS {SILVER_SCHEMA}.silver_offre_competence (
            id BIGSERIAL PRIMARY KEY,
            offer_id TEXT NOT NULL REFERENCES {SILVER_OFFERS_TABLE}(offer_id) ON DELETE CASCADE,
            competence_id BIGINT NOT NULL REFERENCES ft.dim_competence(competence_id),
            exigence TEXT
        );
        CREATE UNIQUE INDEX IF NOT EXISTS ux_silver_offre_competence
            ON {SILVER_SCHEMA}.silver_offre_competence(offer_id, competence_id, COALESCE(exigence,''));
        """,
        f"""
        CREATE TABLE IF NOT EXISTS {SILVER_SCHEMA}.silver_offre_langue (
            id BIGSERIAL PRIMARY KEY,
            offer_id TEXT NOT NULL REFERENCES {SILVER_OFFERS_TABLE}(offer_id) ON DELETE CASCADE,
            langue_libelle TEXT NOT NULL REFERENCES ft.dim_langue(libelle),
            exigence TEXT
        );
        CREATE UNIQUE INDEX IF NOT EXISTS ux_silver_offre_langue
            ON {SILVER_SCHEMA}.silver_offre_langue(offer_id, langue_libelle, COALESCE(exigence,''));
        """,
        f"""
        CREATE TABLE IF NOT EXISTS {SILVER_SCHEMA}.silver_offre_permis (
            id BIGSERIAL PRIMARY KEY,
            offer_id TEXT NOT NULL REFERENCES {SILVER_OFFERS_TABLE}(offer_id) ON DELETE CASCADE,
            permis_code TEXT NOT NULL REFERENCES ft.dim_permis(code),
            exigence TEXT
        );
        CREATE UNIQUE INDEX IF NOT EXISTS ux_silver_offre_permis
            ON {SILVER_SCHEMA}.silver_offre_permis(offer_id, permis_code, COALESCE(exigence,''));
        """,
        f"""
        CREATE TABLE IF NOT EXISTS {SILVER_SCHEMA}.silver_offre_qualite (
            id BIGSERIAL PRIMARY KEY,
            offer_id TEXT NOT NULL REFERENCES {SILVER_OFFERS_TABLE}(offer_id) ON DELETE CASCADE,
            qualite_id BIGINT NOT NULL REFERENCES ft.dim_qualite_professionnelle(qualite_id)
        );
        CREATE UNIQUE INDEX IF NOT EXISTS ux_silver_offre_qualite
            ON {SILVER_SCHEMA}.silver_offre_qualite(offer_id, qualite_id);
        """,
        f"""
        CREATE TABLE IF NOT EXISTS {SILVER_SCHEMA}.silver_offre_salaire_complement (
            id BIGSERIAL PRIMARY KEY,
            offer_id TEXT NOT NULL REFERENCES {SILVER_OFFERS_TABLE}(offer_id) ON DELETE CASCADE,
            code TEXT NOT NULL REFERENCES ft.dim_salaire_complement(code)
        );
        CREATE UNIQUE INDEX IF NOT EXISTS ux_silver_offre_salcomp
            ON {SILVER_SCHEMA}.silver_offre_salaire_complement(offer_id, code);
        """,
        f"""
        CREATE TABLE IF NOT EXISTS {SILVER_SCHEMA}.silver_offre_formation (
            id BIGSERIAL PRIMARY KEY,
            offer_id TEXT NOT NULL REFERENCES {SILVER_OFFERS_TABLE}(offer_id) ON DELETE CASCADE,
            niveau_libelle TEXT,
            domaine_libelle TEXT,
            code_formation TEXT,
            commentaire TEXT,
            exigence TEXT
        );
        CREATE UNIQUE INDEX IF NOT EXISTS ux_silver_offre_formation
            ON {SILVER_SCHEMA}.silver_offre_formation(offer_id,
                COALESCE(niveau_libelle,''),
                COALESCE(domaine_libelle,''),
                COALESCE(code_formation,''),
                COALESCE(exigence,''));
        """,
        f"""
        CREATE TABLE IF NOT EXISTS {SILVER_SCHEMA}.silver_offre_partenaire (
            id BIGSERIAL PRIMARY KEY,
            offer_id TEXT NOT NULL REFERENCES {SILVER_OFFERS_TABLE}(offer_id) ON DELETE CASCADE,
            nom TEXT,
            logo TEXT,
            url TEXT
        );
        CREATE UNIQUE INDEX IF NOT EXISTS ux_silver_offre_partenaire
            ON {SILVER_SCHEMA}.silver_offre_partenaire(offer_id, COALESCE(nom,''), COALESCE(logo,''), COALESCE(url,''));
        """,
    ]
    for ddl in child_ddls:
        conn.execute(text(ddl))


def truncate_silver(conn) -> None:
    conn.execute(text(f"TRUNCATE TABLE {SILVER_OFFERS_TABLE} CASCADE;"))


def load_main_table(conn) -> tuple[int, int]:
    sql = f"""
    WITH src AS (
        SELECT
            r.run_id,
            r.object_name,
            r.rome,
            r.dept,
            r.city,
            jsonb_array_elements(r.payload->'resultats') AS o
        FROM {BRONZE_FQN} r
    ),
    prepared AS (
        SELECT
            base.*,
            CASE
                WHEN base.workplace_label_clean LIKE '%-%' THEN trim(split_part(base.workplace_label_clean, '-', 2))
                ELSE base.workplace_label_clean
            END AS workplace_city,
            CASE
                WHEN base.workplace_label_clean LIKE '%-%' THEN upper(trim(split_part(base.workplace_label_clean, '-', 1)))
                WHEN NULLIF(base.dept, '') ~ '^\\d{2,3}$' THEN upper(base.dept)
                ELSE NULL
            END AS workplace_dept
        FROM (
            SELECT
                o->>'id' AS offer_id,
                run_id,
                object_name,
                rome,
                NULL AS dept,
                NULL AS city,
                NULLIF(
                    trim(
                        regexp_replace(
                            translate(
                                COALESCE(o->'lieuTravail'->>'libelle', ''),
                                chr(160) || chr(8239) || chr(8211) || chr(8212) || chr(8722),
                                '  ---'
                            ),
                            '\s+',
                            ' ',
                            'g'
                        )
                    ),
                    ''
                ) AS workplace_label_clean,
                o,
                o->>'intitule' AS title,
                o->>'description' AS description,
                ROW_NUMBER() OVER (
                    PARTITION BY (o->>'id')
                    ORDER BY
                        NULLIF(o->>'dateActualisation', '')::timestamptz DESC,
                        NULLIF(o->>'dateCreation', '')::timestamptz DESC,
                        r.run_id DESC
                ) AS rn
            FROM src r
            WHERE NULLIF(o->>'id', '') IS NOT NULL
        ) base
    ),
    location AS (
        SELECT
            p.*,
            NULLIF(p.o->'lieuTravail'->>'codePostal', '') AS postal_raw,
            NULLIF(p.o->'lieuTravail'->>'commune', '') AS insee_raw
        FROM prepared p
    ),
    enriched AS (
        SELECT
            l.*,
            COALESCE(m.code_insee_clean, l.insee_raw) AS code_insee_clean,
            COALESCE(m.postal_clean, l.postal_raw) AS postal_clean,
            CASE
                WHEN m.ville_clean IS NOT NULL THEN m.ville_clean
                WHEN NULLIF(l.workplace_city, '') IS NOT NULL THEN initcap(lower(l.workplace_city))
                WHEN NULLIF(l.city, '') IS NOT NULL THEN initcap(lower(l.city))
                ELSE NULL
            END AS ville_clean
        FROM location l
        LEFT JOIN LATERAL (
            SELECT
                dc.code AS code_insee_clean,
                dc.codePostal AS postal_clean,
                initcap(lower(dc.libelle)) AS ville_clean
            FROM ft.dim_commune dc
            WHERE dc.code = l.insee_raw
               OR (
                    l.insee_raw IS NULL
                    AND l.postal_raw IS NOT NULL
                    AND dc.codePostal = l.postal_raw
                    AND (
                        NULLIF(l.workplace_city, '') IS NULL
                        OR lower(dc.libelle) = lower(l.workplace_city)
                    )
               )
            ORDER BY
                CASE WHEN dc.code = l.insee_raw THEN 0 ELSE 1 END,
                dc.code
            LIMIT 1
        ) AS m ON TRUE
    )
    INSERT INTO {SILVER_OFFERS_TABLE} (
        offer_id,
        run_id,
        source_file,
        departement,
        ville,
        title,
        description,
        teletravail,
        date_pub_timestamp,
        date_actualisation,
        type_contrat_code,
        nature_contrat_code,
        rome_code,
        rome_libelle,
        appellation_libelle,
        code_naf,
        secteur_activite_code,
        workplace_label,
        postal_code,
        commune,
        code_insee,
        latitude,
        longitude,
        entreprise_nom,
        entreprise_description,
        entreprise_adaptee,
        tranche_effectif,
        entreprise_logo,
        entreprise_url,
        duree_travail_libelle,
        duree_travail_libelle_converti,
        alternance,
        accessible_th,
        offres_manque_candidats,
        nombre_postes,
        experience_exige,
        experience_libelle,
        experience_commentaire,
        qualification_code,
        qualification_libelle,
        deplacement_code,
        deplacement_libelle,
        salaire_libelle,
        salaire_commentaire,
        salaire_complement1,
        salaire_complement2,
        salaire_min,
        salaire_max,
        origine_offre,
        url_origine,
        partenaire_count,
        contact_nom,
        contact_telephone,
        contact_courriel,
        contact_coordonnees1,
        contact_coordonnees2,
        contact_coordonnees3,
        contact_url_postulation,
        agence_courriel,
        agence_telephone
    )
    SELECT
        e.offer_id,
        e.run_id,
        e.object_name,
        COALESCE(e.workplace_dept, NULLIF(e.dept, '')),
        e.ville_clean,
        e.title,
        e.description,
        CASE
            WHEN COALESCE(e.description, '') ILIKE '%teletravail%'
                 OR COALESCE(e.description, '') ILIKE '%télétravail%'
            THEN TRUE ELSE FALSE END AS teletravail,
        NULLIF(e.o->>'dateCreation', '')::timestamptz AS date_pub_timestamp,
        NULLIF(e.o->>'dateActualisation', '')::timestamptz AS date_actualisation,
        e.o->>'typeContrat' AS type_contrat_code,
        e.o->>'natureContrat' AS nature_contrat_code,
        e.o->>'romeCode' AS rome_code,
        e.o->>'romeLibelle' AS rome_libelle,
        e.o->>'appellationlibelle' AS appellation_libelle,
        e.o->>'codeNAF' AS code_naf,
        e.o->>'secteurActivite' AS secteur_activite_code,
        COALESCE(e.workplace_label_clean, NULLIF(e.o->'lieuTravail'->>'libelle', '')) AS workplace_label,
        e.postal_clean AS postal_code,
        e.code_insee_clean AS commune,
        e.code_insee_clean AS code_insee,
        NULLIF(e.o->'lieuTravail'->>'latitude', '')::double precision AS latitude,
        NULLIF(e.o->'lieuTravail'->>'longitude', '')::double precision AS longitude,
        e.o->'entreprise'->>'nom' AS entreprise_nom,
        e.o->'entreprise'->>'description' AS entreprise_description,
        COALESCE((NULLIF(e.o->>'entrepriseAdaptee', ''))::boolean, FALSE) AS entreprise_adaptee,
        e.o->>'trancheEffectifEtab' AS tranche_effectif,
        e.o->'entreprise'->>'logo' AS entreprise_logo,
        e.o->'entreprise'->>'url' AS entreprise_url,
        CASE
            WHEN e.o->>'dureeTravailLibelle' ILIKE '00h%'
                 OR COALESCE(e.o->>'dureeTravailLibelle', '') = ''
                THEN NULLIF(e.o->>'dureeTravailLibelleConverti', '')
            ELSE e.o->>'dureeTravailLibelle'
        END AS duree_travail_libelle,
        e.o->>'dureeTravailLibelleConverti' AS duree_travail_libelle_converti,
        COALESCE((NULLIF(e.o->>'alternance', ''))::boolean, FALSE) AS alternance,
        COALESCE((NULLIF(e.o->>'accessibleTH', ''))::boolean, FALSE) AS accessible_th,
        COALESCE((NULLIF(e.o->>'offresManqueCandidats', ''))::boolean, FALSE) AS offres_manque_candidats,
        NULLIF(e.o->>'nombrePostes', '')::integer AS nombre_postes,
        e.o->>'experienceExige' AS experience_exige,
        e.o->>'experienceLibelle' AS experience_libelle,
        e.o->>'experienceCommentaire' AS experience_commentaire,
        e.o->>'qualificationCode' AS qualification_code,
        e.o->>'qualificationLibelle' AS qualification_libelle,
        e.o->>'deplacementCode' AS deplacement_code,
        e.o->>'deplacementLibelle' AS deplacement_libelle,
        e.o->'salaire'->>'libelle' AS salaire_libelle,
        e.o->'salaire'->>'commentaire' AS salaire_commentaire,
        e.o->'salaire'->>'complement1' AS salaire_complement1,
        e.o->'salaire'->>'complement2' AS salaire_complement2,
        sal.salary_min,
        sal.salary_max,
        e.o->'origineOffre'->>'origine' AS origine_offre,
        e.o->'origineOffre'->>'urlOrigine' AS url_origine,
        jsonb_array_length(COALESCE(e.o->'origineOffre'->'partenaires', '[]'::jsonb)) AS partenaire_count,
        e.o->'contact'->>'nom' AS contact_nom,
        e.o->'contact'->>'telephone' AS contact_telephone,
        e.o->'contact'->>'courriel' AS contact_courriel,
        e.o->'contact'->>'coordonnees1' AS contact_coordonnees1,
        e.o->'contact'->>'coordonnees2' AS contact_coordonnees2,
        e.o->'contact'->>'coordonnees3' AS contact_coordonnees3,
        e.o->'contact'->>'urlPostulation' AS contact_url_postulation,
        e.o->'agence'->>'courriel' AS agence_courriel,
        e.o->'agence'->>'telephone' AS agence_telephone
    FROM enriched e
    LEFT JOIN LATERAL ft.parse_salary_range(e.o->'salaire'->>'libelle') sal ON TRUE
    WHERE e.rn = 1
    ON CONFLICT (offer_id) DO UPDATE SET
        run_id = EXCLUDED.run_id,
        source_file = EXCLUDED.source_file,
        departement = EXCLUDED.departement,
        ville = EXCLUDED.ville,
        title = EXCLUDED.title,
        description = EXCLUDED.description,
        teletravail = EXCLUDED.teletravail,
        date_pub_timestamp = EXCLUDED.date_pub_timestamp,
        date_actualisation = EXCLUDED.date_actualisation,
        type_contrat_code = EXCLUDED.type_contrat_code,
        nature_contrat_code = EXCLUDED.nature_contrat_code,
        rome_code = EXCLUDED.rome_code,
        rome_libelle = EXCLUDED.rome_libelle,
        appellation_libelle = EXCLUDED.appellation_libelle,
        code_naf = EXCLUDED.code_naf,
        secteur_activite_code = EXCLUDED.secteur_activite_code,
        workplace_label = EXCLUDED.workplace_label,
        postal_code = EXCLUDED.postal_code,
        commune = EXCLUDED.commune,
        code_insee = EXCLUDED.code_insee,
        latitude = EXCLUDED.latitude,
        longitude = EXCLUDED.longitude,
        entreprise_nom = EXCLUDED.entreprise_nom,
        entreprise_description = EXCLUDED.entreprise_description,
        entreprise_adaptee = EXCLUDED.entreprise_adaptee,
        tranche_effectif = EXCLUDED.tranche_effectif,
        entreprise_logo = EXCLUDED.entreprise_logo,
        entreprise_url = EXCLUDED.entreprise_url,
        duree_travail_libelle = EXCLUDED.duree_travail_libelle,
        duree_travail_libelle_converti = EXCLUDED.duree_travail_libelle_converti,
        alternance = EXCLUDED.alternance,
        accessible_th = EXCLUDED.accessible_th,
        offres_manque_candidats = EXCLUDED.offres_manque_candidats,
        nombre_postes = EXCLUDED.nombre_postes,
        experience_exige = EXCLUDED.experience_exige,
        experience_libelle = EXCLUDED.experience_libelle,
        experience_commentaire = EXCLUDED.experience_commentaire,
        qualification_code = EXCLUDED.qualification_code,
        qualification_libelle = EXCLUDED.qualification_libelle,
        deplacement_code = EXCLUDED.deplacement_code,
        deplacement_libelle = EXCLUDED.deplacement_libelle,
        salaire_libelle = EXCLUDED.salaire_libelle,
        salaire_commentaire = EXCLUDED.salaire_commentaire,
        salaire_complement1 = EXCLUDED.salaire_complement1,
        salaire_complement2 = EXCLUDED.salaire_complement2,
        salaire_min = EXCLUDED.salaire_min,
        salaire_max = EXCLUDED.salaire_max,
        origine_offre = EXCLUDED.origine_offre,
        url_origine = EXCLUDED.url_origine,
        partenaire_count = EXCLUDED.partenaire_count,
        contact_nom = EXCLUDED.contact_nom,
        contact_telephone = EXCLUDED.contact_telephone,
        contact_courriel = EXCLUDED.contact_courriel,
        contact_coordonnees1 = EXCLUDED.contact_coordonnees1,
        contact_coordonnees2 = EXCLUDED.contact_coordonnees2,
        contact_coordonnees3 = EXCLUDED.contact_coordonnees3,
        contact_url_postulation = EXCLUDED.contact_url_postulation,
        agence_courriel = EXCLUDED.agence_courriel,
        agence_telephone = EXCLUDED.agence_telephone,
        silver_loaded_at = now()
    RETURNING (xmax = 0) AS inserted;
    """
    result = conn.execute(text(sql))
    rows = result.fetchall()
    inserted = sum(1 for row in rows if row.inserted)
    updated = len(rows) - inserted
    return inserted, updated


def load_child_tables(conn) -> Dict[str, int]:
    counts: Dict[str, int] = {}

    def run(name: str, sql: str):
        res = conn.execute(text(sql))
        counts[name] = res.rowcount or 0

    run(
        "competences",
        f"""
        INSERT INTO {SILVER_SCHEMA}.silver_offre_competence (offer_id, competence_id, exigence)
        SELECT DISTINCT
            o->>'id',
            dc.competence_id,
            NULLIF(c->>'exigence', '')
        FROM {BRONZE_FQN} r
        CROSS JOIN LATERAL jsonb_array_elements(r.payload->'resultats') o
        CROSS JOIN LATERAL jsonb_array_elements(COALESCE(o->'competences', '[]'::jsonb)) c
        LEFT JOIN ft.dim_competence dc ON dc.lookup_key = CASE
            WHEN NULLIF(c->>'code', '') IS NOT NULL THEN CONCAT('code::', NULLIF(c->>'code', ''))
            ELSE CONCAT('libelle::', LOWER(NULLIF(c->>'libelle', '')))
        END
        WHERE NULLIF(o->>'id', '') IS NOT NULL
          AND dc.competence_id IS NOT NULL
        ON CONFLICT DO NOTHING;
        """
    )

    run(
        "langues",
        f"""
        INSERT INTO {SILVER_SCHEMA}.silver_offre_langue (offer_id, langue_libelle, exigence)
        SELECT DISTINCT
            o->>'id',
            dl.libelle,
            NULLIF(l->>'exigence', '')
        FROM {BRONZE_FQN} r
        CROSS JOIN LATERAL jsonb_array_elements(r.payload->'resultats') o
        CROSS JOIN LATERAL jsonb_array_elements(COALESCE(o->'langues', '[]'::jsonb)) l
        LEFT JOIN ft.dim_langue dl ON LOWER(dl.libelle) = LOWER(NULLIF(l->>'libelle', ''))
        WHERE NULLIF(o->>'id', '') IS NOT NULL
          AND dl.libelle IS NOT NULL
        ON CONFLICT DO NOTHING;
        """
    )

    run(
        "formations",
        f"""
        INSERT INTO {SILVER_SCHEMA}.silver_offre_formation (offer_id, niveau_libelle, domaine_libelle, code_formation, commentaire, exigence)
        SELECT DISTINCT
            o->>'id',
            NULLIF(f->>'niveauLibelle', ''),
            NULLIF(f->>'domaineLibelle', ''),
            NULLIF(f->>'codeFormation', ''),
            NULLIF(f->>'commentaire', ''),
            NULLIF(f->>'exigence', '')
        FROM {BRONZE_FQN} r
        CROSS JOIN LATERAL jsonb_array_elements(r.payload->'resultats') o
        CROSS JOIN LATERAL jsonb_array_elements(COALESCE(o->'formations', '[]'::jsonb)) f
        WHERE NULLIF(o->>'id', '') IS NOT NULL
        ON CONFLICT DO NOTHING;
        """
    )

    run(
        "permis",
        f"""
        INSERT INTO {SILVER_SCHEMA}.silver_offre_permis (offer_id, permis_code, exigence)
        SELECT DISTINCT
            o->>'id',
            dp.code,
            NULLIF(p->>'exigence', '')
        FROM {BRONZE_FQN} r
        CROSS JOIN LATERAL jsonb_array_elements(r.payload->'resultats') o
        CROSS JOIN LATERAL jsonb_array_elements(COALESCE(o->'permis', '[]'::jsonb)) p
        LEFT JOIN ft.dim_permis dp ON (
            (NULLIF(p->>'code', '') <> '' AND dp.code = NULLIF(p->>'code', ''))
            OR (NULLIF(p->>'code', '') = '' AND LOWER(dp.libelle) = LOWER(NULLIF(p->>'libelle', '')))
        )
        WHERE NULLIF(o->>'id', '') IS NOT NULL
          AND dp.code IS NOT NULL
        ON CONFLICT DO NOTHING;
        """
    )

    run(
        "qualites",
        f"""
        INSERT INTO {SILVER_SCHEMA}.silver_offre_qualite (offer_id, qualite_id)
        SELECT DISTINCT
            o->>'id',
            dq.qualite_id
        FROM {BRONZE_FQN} r
        CROSS JOIN LATERAL jsonb_array_elements(r.payload->'resultats') o
        CROSS JOIN LATERAL jsonb_array_elements(COALESCE(o->'qualitesProfessionnelles', '[]'::jsonb)) q
        LEFT JOIN ft.dim_qualite_professionnelle dq ON dq.lookup_key = LOWER(NULLIF(q->>'libelle', ''))
        WHERE NULLIF(o->>'id', '') IS NOT NULL
          AND dq.qualite_id IS NOT NULL
        ON CONFLICT DO NOTHING;
        """
    )

    run(
        "salaire_complements",
        f"""
        INSERT INTO {SILVER_SCHEMA}.silver_offre_salaire_complement (offer_id, code)
        SELECT DISTINCT
            o->>'id',
            COALESCE(dsc.code, dsc_lbl.code) AS comp_code
        FROM {BRONZE_FQN} r
        CROSS JOIN LATERAL jsonb_array_elements(r.payload->'resultats') o
        CROSS JOIN LATERAL jsonb_array_elements(COALESCE(o->'salaire'->'listeComplements', '[]'::jsonb)) c
        LEFT JOIN ft.dim_salaire_complement dsc ON NULLIF(c->>'code', '') = dsc.code
        LEFT JOIN ft.dim_salaire_complement dsc_lbl ON NULLIF(c->>'code', '') IS NULL
            AND LOWER(dsc_lbl.libelle) = LOWER(NULLIF(c->>'libelle', ''))
        WHERE NULLIF(o->>'id', '') IS NOT NULL
          AND COALESCE(dsc.code, dsc_lbl.code) IS NOT NULL
        ON CONFLICT DO NOTHING;
        """
    )

    run(
        "partenaires",
        f"""
        INSERT INTO {SILVER_SCHEMA}.silver_offre_partenaire (offer_id, nom, logo, url)
        SELECT DISTINCT
            o->>'id',
            NULLIF(p->>'nom', ''),
            NULLIF(p->>'logo', ''),
            NULLIF(p->>'url', '')
        FROM {BRONZE_FQN} r
        CROSS JOIN LATERAL jsonb_array_elements(r.payload->'resultats') o
        CROSS JOIN LATERAL jsonb_array_elements(COALESCE(o->'origineOffre'->'partenaires', '[]'::jsonb)) p
        WHERE NULLIF(o->>'id', '') IS NOT NULL
        ON CONFLICT DO NOTHING;
        """
    )

    return counts


def main() -> None:
    engine = get_pg_engine()
    with engine.begin() as conn:
        log.info("Chargement des référentiels JSON…")
        load_json_referentials(conn)
        log.info("Chargement des dimensions CSV…")
        load_csv_dimensions(conn)
        log.info("Création fonction parse salaire…")
        ensure_salary_function(conn)
        log.info("Création tables silver…")
        ensure_silver_tables(conn)
        log.info("Reset table offres…")
        truncate_silver(conn)
        log.info("Insertion table offres…")
        inserted, updated = load_main_table(conn)
        log.info("Offres silver inserted=%s updated=%s", inserted, updated)
        log.info("Chargement des tables de liaisons…")
        counts = load_child_tables(conn)
        for name, value in counts.items():
            log.info("Table %s → %s lignes", name, value)

    print(
        f"OK | silver_offres inserted={inserted} updated={updated} | "
        + ", ".join(f"{k}={v}" for k, v in counts.items())
    )


if __name__ == "__main__":
    main()
