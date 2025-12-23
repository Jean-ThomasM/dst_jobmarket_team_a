import logging
from sqlalchemy import text
from connect_postgres import get_pg_engine

log = logging.getLogger("build_ft_silver_offres_flat")
logging.basicConfig(level="INFO", format="%(asctime)s %(levelname)s %(message)s")

DDL = """
CREATE SCHEMA IF NOT EXISTS ft;

-- Table SILVER (une ligne = une offre FT)
CREATE TABLE IF NOT EXISTS ft.silver_offres_flat (
  -- Identité
  offre_id                    TEXT PRIMARY KEY,
  run_id                      TEXT,
  object_name                 TEXT,
  rome                        TEXT,
  dept                        TEXT,
  city                        TEXT,

  -- Métier
  intitule                    TEXT,
  description                 TEXT,
  dateCreation                timestamptz,
  dateActualisation           timestamptz,
  typeContrat                 TEXT,
  typeContratLibelle          TEXT,
  natureContrat               TEXT,
  romeCode                    TEXT,
  romeLibelle                 TEXT,
  appellationlibelle          TEXT,

  -- Localisation brute
  lieu_libelle                TEXT,
  codePostal                  TEXT,
  commune                     TEXT,    -- colonne bronze (souvent non-INSEE)
  codeINSEE                   TEXT,    -- colonne bronze (si dispo)
  latitude                    double precision,
  longitude                   double precision,

  -- Entreprise & autres
  entreprise_nom              TEXT,
  dureeTravailLibelle         TEXT,
  dureeTravailLibelleConverti TEXT,
  alternance                  boolean,
  accessibleTH                boolean,
  offresManqueCandidats       boolean,
  salaire_libelle             TEXT,
  salaire_commentaire         TEXT,
  url_origine                 TEXT,

  -- ====== Enrichissements SILVER ======
  insee_commune               TEXT,    -- GARDÉ : code INSEE (bronze.codeINSEE sinon bronze.commune)
  dept_std                    TEXT,    -- département standardisé
  ville_std                   TEXT,    -- ville nettoyée depuis "NN - Ville"

  -- Agrégats enfants
  competences_codes           TEXT[],
  competences_labels          TEXT[],
  langues                     TEXT[],
  formations_niveaux          TEXT[],
  formations_domaines         TEXT[],
  formations_codes            TEXT[],  -- codeFormation si dispo
  avantages                   TEXT[],  -- salaire.listeComplements[].libelle

  -- Versions texte (pratique BI)
  competences_codes_txt       TEXT,
  competences_labels_txt      TEXT,
  langues_txt                 TEXT,
  formations_niveaux_txt      TEXT,
  formations_domaines_txt     TEXT,
  formations_codes_txt        TEXT,
  avantages_txt               TEXT,

  -- Salaire parsé (best-effort)
  salaire_min                 numeric(12,2),
  salaire_max                 numeric(12,2),
  salaire_periode             TEXT,     -- 'an' | 'mois' | 'jour' | NULL

  refreshed_at                timestamptz DEFAULT now()
);

-- Table fille : qualités professionnelles
CREATE TABLE IF NOT EXISTS ft.silver_offres_qualites (
  offre_id    TEXT NOT NULL,
  libelle     TEXT,
  description TEXT
);

CREATE UNIQUE INDEX IF NOT EXISTS ux_silver_qualites
ON ft.silver_offres_qualites (
  offre_id,
  COALESCE(libelle, ''),
  COALESCE(description, '')
);

-- Table fille : compléments de salaire (code + libellé)
CREATE TABLE IF NOT EXISTS ft.silver_offres_salaire_complements (
  offre_id TEXT NOT NULL,
  code     TEXT,
  libelle  TEXT
);

CREATE UNIQUE INDEX IF NOT EXISTS ux_silver_salaire_compl
ON ft.silver_offres_salaire_complements (
  offre_id,
  COALESCE(code, ''),
  COALESCE(libelle, '')
);
"""


INSERT_SQL = """
WITH
-- Compétences
comp AS (
  SELECT
    id_offre,
    ARRAY_AGG(DISTINCT code)    FILTER (WHERE code    IS NOT NULL AND code <> '') AS competences_codes,
    ARRAY_AGG(DISTINCT libelle) FILTER (WHERE libelle IS NOT NULL AND libelle <> '') AS competences_labels
  FROM ft.bronze_ft_offres_competences
  GROUP BY id_offre
),
-- Langues
lang AS (
  SELECT
    id_offre,
    ARRAY_AGG(DISTINCT libelle) FILTER (WHERE libelle IS NOT NULL AND libelle <> '') AS langues
  FROM ft.bronze_ft_offres_langues
  GROUP BY id_offre
),
-- Formations (avec codeFormation)
form AS (
  SELECT
    id_offre,
    ARRAY_AGG(DISTINCT niveauLibelle)  FILTER (WHERE niveauLibelle  IS NOT NULL AND niveauLibelle  <> '') AS formations_niveaux,
    ARRAY_AGG(DISTINCT domaineLibelle) FILTER (WHERE domaineLibelle IS NOT NULL AND domaineLibelle <> '') AS formations_domaines,
    ARRAY_AGG(DISTINCT codeFormation)  FILTER (WHERE codeFormation  IS NOT NULL AND codeFormation  <> '') AS formations_codes
  FROM ft.bronze_ft_offres_formations
  GROUP BY id_offre
),
-- Avantages salaire (depuis le JSON brut stocké en bronze.raw_offer)
benefs AS (
  SELECT
    o.id AS id_offre,
    ARRAY_AGG(DISTINCT b->>'libelle')
      FILTER (WHERE b ? 'libelle' AND NULLIF(b->>'libelle','') IS NOT NULL) AS avantages
  FROM ft.bronze_ft_offres_emplois o
  LEFT JOIN LATERAL
    jsonb_array_elements(COALESCE(o.raw_offer->'salaire'->'listeComplements', '[]'::jsonb)) b
    ON TRUE
  GROUP BY o.id
)
INSERT INTO ft.silver_offres_flat (
  offre_id, run_id, object_name, rome, dept, city,
  intitule, description, dateCreation, dateActualisation,
  typeContrat, typeContratLibelle, natureContrat,
  romeCode, romeLibelle, appellationlibelle,
  lieu_libelle, codePostal, commune, codeINSEE, latitude, longitude,
  entreprise_nom, dureeTravailLibelle, dureeTravailLibelleConverti,
  alternance, accessibleTH, offresManqueCandidats,
  salaire_libelle, salaire_commentaire, url_origine,

  insee_commune, dept_std, ville_std,

  competences_codes, competences_labels, langues,
  formations_niveaux, formations_domaines, formations_codes,
  avantages,

  competences_codes_txt, competences_labels_txt, langues_txt,
  formations_niveaux_txt, formations_domaines_txt, formations_codes_txt,
  avantages_txt,

  salaire_min, salaire_max, salaire_periode,
  refreshed_at
)
SELECT
  o.id, o.run_id, o.object_name, o.rome, o.dept, o.city,
  o.intitule, o.description, o.dateCreation, o.dateActualisation,
  o.typeContrat, o.typeContratLibelle, o.natureContrat,
  o.romeCode, o.romeLibelle, o.appellationlibelle,
  o.lieu_libelle, o.codePostal, o.commune, o.codeINSEE, o.latitude, o.longitude,
  o.entreprise_nom, o.dureeTravailLibelle, o.dureeTravailLibelleConverti,
  o.alternance, o.accessibleTH, o.offresManqueCandidats,
  o.salaire_libelle, o.salaire_commentaire, o.url_origine,

  -- ===== INSEE conservé =====
  COALESCE(NULLIF(o.codeINSEE,''), NULLIF(o.commune,'')) AS insee_commune,

  -- ===== dept_std : libellé "NN - " → CP → INSEE (DOM/Corse OK) =====
  COALESCE(
    NULLIF(TRIM(o.dept), ''),

    -- 1) depuis le libellé "NN - VILLE"
    NULLIF(NULLIF(REGEXP_REPLACE(SPLIT_PART(o.lieu_libelle, ' - ', 1), '\\D', '', 'g'), ''), ''),

    -- 2) depuis codePostal
    CASE
      WHEN o.codePostal ~ '^[0-9]{5}$' AND SUBSTRING(o.codePostal,1,3) BETWEEN '971' AND '976'
        THEN SUBSTRING(o.codePostal,1,3)
      WHEN o.codePostal ~ '^[0-9]{5}$' AND SUBSTRING(o.codePostal,1,2) IN ('98','99')
        THEN SUBSTRING(o.codePostal,1,3)
      WHEN o.codePostal ~ '^[0-9]{5}$'
        THEN SUBSTRING(o.codePostal,1,2)
      ELSE NULL
    END,

    -- 3) depuis INSEE (commune) → CORSE 2A/2B gérée si alphanum
    CASE
      WHEN COALESCE(NULLIF(o.codeINSEE,''), NULLIF(o.commune,'')) ~ '^(2A|2B)[0-9]{3}$'
        THEN SUBSTRING(COALESCE(NULLIF(o.codeINSEE,''), NULLIF(o.commune,'')) ,1,2)
      WHEN COALESCE(NULLIF(o.codeINSEE,''), NULLIF(o.commune,'')) ~ '^[0-9]{5}$'
        THEN SUBSTRING(COALESCE(NULLIF(o.codeINSEE,''), NULLIF(o.commune,'')) ,1,2)
      ELSE NULL
    END
  ) AS dept_std,

  -- ===== ville_std : propre, on respecte la casse existante =====
  CASE
    WHEN o.lieu_libelle ILIKE '% - %' THEN
      TRIM(REGEXP_REPLACE(SPLIT_PART(o.lieu_libelle, ' - ', 2), '\\s+', ' ', 'g'))
    ELSE NULL
  END AS ville_std,

  -- Agrégats enfants
  c.competences_codes,
  c.competences_labels,
  l.langues,
  f.formations_niveaux,
  f.formations_domaines,
  f.formations_codes,
  b.avantages,

  -- Versions texte
  ARRAY_TO_STRING(c.competences_codes,   '; ') AS competences_codes_txt,
  ARRAY_TO_STRING(c.competences_labels,  '; ') AS competences_labels_txt,
  ARRAY_TO_STRING(l.langues,             '; ') AS langues_txt,
  ARRAY_TO_STRING(f.formations_niveaux,  '; ') AS formations_niveaux_txt,
  ARRAY_TO_STRING(f.formations_domaines, '; ') AS formations_domaines_txt,
  ARRAY_TO_STRING(f.formations_codes,    '; ') AS formations_codes_txt,
  ARRAY_TO_STRING(b.avantages,           '; ') AS avantages_txt,

  -- Salaire parsé (best-effort)
  CASE
    WHEN o.salaire_libelle ~ '[0-9]'
    THEN (
      REGEXP_REPLACE(  -- gérer 'k' → '000'
        CASE
          -- s'il y a une virgule, on considère la virgule comme séparateur décimal
          WHEN (regexp_match(o.salaire_libelle, '([0-9][0-9\\., ]+)'))[1] LIKE '%,%'
            THEN REPLACE(
                   REPLACE(
                     REGEXP_REPLACE((regexp_match(o.salaire_libelle, '([0-9][0-9\\., ]+)'))[1],
                                    '[^0-9\\.,kK]', '', 'g'),
                     '.', ''      -- enlever les points de milliers
                   ),
                   ',', '.'       -- virgule → point décimal
                 )
          ELSE
            -- sinon on uniformise et on garde que chiffres/point
            REGEXP_REPLACE(
              REPLACE(
                REGEXP_REPLACE((regexp_match(o.salaire_libelle, '([0-9][0-9\\., ]+)'))[1],
                               '[^0-9\\.,kK]', '', 'g'),
                ',', '.'
              ),
              '[^0-9\\.]', '', 'g'
            )
        END,
        '[kK]', '000', 'g'
      )
    )::numeric
    ELSE NULL
  END AS salaire_min,

  CASE
    WHEN o.salaire_libelle ~ 'à\\s*([0-9][0-9\\., ]+)'
    THEN (
      REGEXP_REPLACE(
        CASE
          WHEN (regexp_match(o.salaire_libelle, 'à\\s*([0-9][0-9\\., ]+)'))[1] LIKE '%,%'
            THEN REPLACE(
                   REPLACE(
                     REGEXP_REPLACE((regexp_match(o.salaire_libelle, 'à\\s*([0-9][0-9\\., ]+)'))[1],
                                    '[^0-9\\.,kK]', '', 'g'),
                     '.', ''
                   ),
                   ',', '.'
                 )
          ELSE
            REGEXP_REPLACE(
              REPLACE(
                REGEXP_REPLACE((regexp_match(o.salaire_libelle, 'à\\s*([0-9][0-9\\., ]+)'))[1],
                               '[^0-9\\.,kK]', '', 'g'),
                ',', '.'
              ),
              '[^0-9\\.]', '', 'g'
            )
        END,
        '[kK]', '000', 'g'
      )
    )::numeric
    ELSE NULL
  END AS salaire_max,

  CASE
    WHEN o.salaire_libelle ILIKE '%annuel%' OR o.salaire_libelle ILIKE '%an%' THEN 'an'
    WHEN o.salaire_libelle ILIKE '%mois%'                                     THEN 'mois'
    WHEN o.salaire_libelle ILIKE '%jour%'                                     THEN 'jour'
    ELSE NULL
  END AS salaire_periode,

  now() AS refreshed_at

FROM ft.bronze_ft_offres_emplois o
LEFT JOIN comp  c ON c.id_offre = o.id
LEFT JOIN lang  l ON l.id_offre = o.id
LEFT JOIN form  f ON f.id_offre = o.id
LEFT JOIN benefs b ON b.id_offre = o.id
;
"""

INSERT_QUALITES_SQL = """
TRUNCATE TABLE ft.silver_offres_qualites;

INSERT INTO ft.silver_offres_qualites (offre_id, libelle, description)
SELECT DISTINCT
  o.id AS offre_id,
  q->>'libelle'     AS libelle,
  COALESCE(q->>'description', '') AS description
FROM ft.bronze_ft_offres_emplois o
LEFT JOIN LATERAL
  jsonb_array_elements(
    COALESCE(o.raw_offer->'qualitesProfessionnelles', '[]'::jsonb)
  ) AS q
  ON TRUE
WHERE q ? 'libelle'
  AND NULLIF(q->>'libelle', '') IS NOT NULL;
"""

INSERT_SALAIRE_COMPLEMENTS_SQL = """
TRUNCATE TABLE ft.silver_offres_salaire_complements;

INSERT INTO ft.silver_offres_salaire_complements (offre_id, code, libelle)
SELECT DISTINCT
  o.id AS offre_id,
  c->>'code'    AS code,
  c->>'libelle' AS libelle
FROM ft.bronze_ft_offres_emplois o
LEFT JOIN LATERAL
  jsonb_array_elements(
    COALESCE(o.raw_offer->'salaire'->'listeComplements', '[]'::jsonb)
  ) AS c
  ON TRUE
WHERE (c ? 'code' OR c ? 'libelle')
  AND (NULLIF(c->>'code', '') IS NOT NULL OR NULLIF(c->>'libelle', '') IS NOT NULL);
"""


INDEXES = """
CREATE INDEX IF NOT EXISTS ix_silver_offres_flat_romeCode   ON ft.silver_offres_flat(romeCode);
CREATE INDEX IF NOT EXISTS ix_silver_offres_flat_dept_std   ON ft.silver_offres_flat(dept_std);
CREATE INDEX IF NOT EXISTS ix_silver_offres_flat_date       ON ft.silver_offres_flat(dateActualisation DESC);
CREATE INDEX IF NOT EXISTS ix_silver_offres_flat_insee      ON ft.silver_offres_flat(insee_commune);
"""

def main():
    eng = get_pg_engine()
    with eng.begin() as conn:
        conn.execute(text(DDL))
        conn.execute(text("TRUNCATE TABLE ft.silver_offres_flat;"))
        conn.execute(text(INSERT_SQL))
        # Nouvelles tables filles SILVER
        conn.execute(text(INSERT_QUALITES_SQL))
        conn.execute(text(INSERT_SALAIRE_COMPLEMENTS_SQL))
        conn.execute(text(INDEXES))
    log.info("ft.silver_offres_flat + tables filles rafraîchies ✅ ")

if __name__ == "__main__":
    main()
