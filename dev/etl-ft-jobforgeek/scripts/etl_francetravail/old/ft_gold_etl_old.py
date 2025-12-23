import logging
from sqlalchemy import text
from connect_postgres import get_pg_engine

log = logging.getLogger("gold_offres")
logging.basicConfig(level="INFO", format="%(asctime)s %(levelname)s %(message)s")

DDL = """
CREATE SCHEMA IF NOT EXISTS gold;

-- Table fact principale (une ligne = une offre)
CREATE TABLE IF NOT EXISTS gold.offres (
  offre_id                 TEXT PRIMARY KEY,
  run_id                   TEXT,

  -- Métier
  rome                     TEXT,
  romeCode                 TEXT,
  romeLibelle              TEXT,
  appellationlibelle       TEXT,

  -- Localisation normalisée
  dept_std                 TEXT,
  insee_commune            TEXT,
  ville_std                TEXT,
  codePostal               TEXT,
  latitude                 DOUBLE PRECISION,
  longitude                DOUBLE PRECISION,

  -- Contenu offre
  intitule                 TEXT,
  description              TEXT,
  entreprise_nom           TEXT,
  typeContrat              TEXT,
  natureContrat            TEXT,

  alternance               BOOLEAN,
  accessibleTH             BOOLEAN,
  offresManqueCandidats    BOOLEAN,

  -- Salaire annualisé
  salaire_libelle          TEXT,
  salaire_min_an           NUMERIC(12,2),
  salaire_max_an           NUMERIC(12,2),
  salaire_mid_an           NUMERIC(12,2),

  -- Indice global de qualité (0–100)
  quality_score_global     NUMERIC(5,2),

  -- Temps
  annee                    INT,
  mois_yyyymm              INT,
  trimestre                INT,

  -- Textes agrégés
  competences_txt          TEXT,
  langues_txt              TEXT,
  formations_txt           TEXT,
  qualites_txt             TEXT,
  salaire_complements_txt  TEXT,

  refreshed_at             TIMESTAMPTZ DEFAULT now()
);

-- Dimension des qualités professionnelles
CREATE TABLE IF NOT EXISTS gold.dim_qualite_pro (
  qualite_id  SERIAL PRIMARY KEY,
  libelle     TEXT,
  description TEXT
);

CREATE UNIQUE INDEX IF NOT EXISTS ux_dim_qualite_pro_lbl_desc
ON gold.dim_qualite_pro(
  COALESCE(libelle, ''),
  COALESCE(description, '')
);

-- Table de pont offres <-> qualités
CREATE TABLE IF NOT EXISTS gold.offres_qualites (
  offre_id   TEXT NOT NULL,
  qualite_id INT  NOT NULL
);

CREATE UNIQUE INDEX IF NOT EXISTS ux_offres_qualites
ON gold.offres_qualites(offre_id, qualite_id);

-- Dimension des compléments de salaire
CREATE TABLE IF NOT EXISTS gold.dim_salaire_complement (
  code    TEXT PRIMARY KEY,
  libelle TEXT
);

-- Table de pont offres <-> compléments de salaire
CREATE TABLE IF NOT EXISTS gold.offres_salaire_complements (
  offre_id       TEXT NOT NULL,
  complement_code TEXT NOT NULL
);

CREATE UNIQUE INDEX IF NOT EXISTS ux_offres_salaire_compl
ON gold.offres_salaire_complements(offre_id, complement_code);
"""

FKS = """
DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM information_schema.table_constraints
    WHERE constraint_schema = 'gold'
      AND constraint_name = 'fk_offres_qualites_offre'
  ) THEN
    ALTER TABLE gold.offres_qualites
      ADD CONSTRAINT fk_offres_qualites_offre
      FOREIGN KEY (offre_id) REFERENCES gold.offres(offre_id) ON DELETE CASCADE;
  END IF;

  IF NOT EXISTS (
    SELECT 1 FROM information_schema.table_constraints
    WHERE constraint_schema = 'gold'
      AND constraint_name = 'fk_offres_qualites_dim'
  ) THEN
    ALTER TABLE gold.offres_qualites
      ADD CONSTRAINT fk_offres_qualites_dim
      FOREIGN KEY (qualite_id) REFERENCES gold.dim_qualite_pro(qualite_id) ON DELETE CASCADE;
  END IF;

  IF NOT EXISTS (
    SELECT 1 FROM information_schema.table_constraints
    WHERE constraint_schema = 'gold'
      AND constraint_name = 'fk_offres_salaire_offre'
  ) THEN
    ALTER TABLE gold.offres_salaire_complements
      ADD CONSTRAINT fk_offres_salaire_offre
      FOREIGN KEY (offre_id) REFERENCES gold.offres(offre_id) ON DELETE CASCADE;
  END IF;

  IF NOT EXISTS (
    SELECT 1 FROM information_schema.table_constraints
    WHERE constraint_schema = 'gold'
      AND constraint_name = 'fk_offres_salaire_dim'
  ) THEN
    ALTER TABLE gold.offres_salaire_complements
      ADD CONSTRAINT fk_offres_salaire_dim
      FOREIGN KEY (complement_code) REFERENCES gold.dim_salaire_complement(code) ON DELETE CASCADE;
  END IF;
END $$;
"""


INSERT_OFFRES = """
TRUNCATE TABLE
  gold.offres_qualites,
  gold.offres_salaire_complements,
  gold.offres;

WITH
q AS (
  SELECT
    offre_id,
    STRING_AGG(DISTINCT libelle, '; ' ORDER BY libelle) AS qualites_txt
  FROM ft.silver_offres_qualites
  WHERE libelle IS NOT NULL AND libelle <> ''
  GROUP BY offre_id
),
sc AS (
  SELECT
    offre_id,
    STRING_AGG(DISTINCT libelle, '; ' ORDER BY libelle) AS salaire_complements_txt
  FROM ft.silver_offres_salaire_complements
  WHERE libelle IS NOT NULL AND libelle <> ''
  GROUP BY offre_id
)
INSERT INTO gold.offres (
  offre_id, run_id,
  rome, romeCode, romeLibelle, appellationlibelle,
  dept_std, insee_commune, ville_std, codePostal, latitude, longitude,
  intitule, description, entreprise_nom,
  typeContrat, natureContrat,
  alternance, accessibleTH, offresManqueCandidats,
  salaire_libelle, salaire_min_an, salaire_max_an, salaire_mid_an,
  quality_score_global,
  annee, mois_yyyymm, trimestre,
  competences_txt, langues_txt, formations_txt,
  qualites_txt, salaire_complements_txt,
  refreshed_at
)
SELECT
  s.offre_id, s.run_id,
  LOWER(TRIM(s.rome)),
  LOWER(TRIM(s.romeCode)),
  INITCAP(TRIM(s.romeLibelle)),
  INITCAP(TRIM(s.appellationlibelle)),

  s.dept_std,
  UPPER(LPAD(TRIM(s.insee_commune), 5, '0')) AS insee_commune,
  INITCAP(TRIM(s.ville_std)) AS ville_std,
  LPAD(TRIM(s.codePostal), 5, '0') AS codePostal,
  s.latitude, s.longitude,

  INITCAP(TRIM(s.intitule)) AS intitule,
  s.description,
  INITCAP(TRIM(s.entreprise_nom)) AS entreprise_nom,

  UPPER(TRIM(s.typeContrat)) AS typeContrat,
  INITCAP(TRIM(s.natureContrat)) AS natureContrat,

  s.alternance,
  s.accessibleTH,
  s.offresManqueCandidats,

  s.salaire_libelle,

  -- salaires annualisés (même logique que l'ancien gold)
  COALESCE(
    s.salaire_min *
      CASE s.salaire_periode
        WHEN 'mois' THEN 12
        WHEN 'jour' THEN 218
        ELSE 1
      END,
    NULL
  ) AS salaire_min_an,
  COALESCE(
    s.salaire_max *
      CASE s.salaire_periode
        WHEN 'mois' THEN 12
        WHEN 'jour' THEN 218
        ELSE 1
      END,
    NULL
  ) AS salaire_max_an,
  ROUND(
    CASE
      WHEN s.salaire_min IS NOT NULL AND s.salaire_max IS NOT NULL
        THEN (s.salaire_min + s.salaire_max) / 2
      ELSE s.salaire_min
    END *
    CASE s.salaire_periode
      WHEN 'mois' THEN 12
      WHEN 'jour' THEN 218
      ELSE 1
    END,
  2) AS salaire_mid_an,

  -- Indice de qualité global (0–100)
  (
    -- Salaire (0–40)
    15 * CASE
           WHEN s.salaire_min IS NOT NULL OR s.salaire_max IS NOT NULL
             THEN 1 ELSE 0
         END
    +
    10 * CASE
           WHEN s.salaire_min IS NOT NULL
            AND s.salaire_max IS NOT NULL
            AND s.salaire_max > s.salaire_min
             THEN 1 ELSE 0
         END
    +
    10 * CASE
           WHEN s.salaire_periode IS NOT NULL
             THEN 1 ELSE 0
         END
    +
    5 * CASE
           WHEN sc.salaire_complements_txt IS NULL
                OR sc.salaire_complements_txt = '' THEN 0
           WHEN regexp_split_to_array(sc.salaire_complements_txt, ';\\s*') IS NOT NULL
                AND array_length(
                      regexp_split_to_array(sc.salaire_complements_txt, ';\\s*'),
                      1
                    ) >= 3
             THEN 1
           ELSE 0.5
         END
    +
    -- Temps de travail (0–20)
    10 * CASE
           WHEN s.dureeTravailLibelle IS NOT NULL
            AND s.dureeTravailLibelle <> ''
             THEN 1 ELSE 0
         END
    +
    10 * CASE
           WHEN s.dureeTravailLibelleConverti IS NOT NULL
            AND s.dureeTravailLibelleConverti <> ''
             THEN 1 ELSE 0
         END
    +
    -- Compétences / formations / langues (0–30)
    15 * CASE
           WHEN s.competences_labels_txt IS NOT NULL
            AND s.competences_labels_txt <> ''
             THEN 1 ELSE 0
         END
    +
    10 * CASE
           WHEN s.formations_domaines_txt IS NOT NULL
            AND s.formations_domaines_txt <> ''
             THEN 1 ELSE 0
         END
    +
    5 * CASE
           WHEN s.langues_txt IS NOT NULL
            AND s.langues_txt <> ''
             THEN 1 ELSE 0
         END
    +
    -- Flag offresManqueCandidats (0–10) : info présente ou non
    10 * CASE
           WHEN s.offresManqueCandidats IS NOT NULL
             THEN 1 ELSE 0
         END
  ) AS quality_score_global,

  EXTRACT(YEAR FROM COALESCE(s.dateActualisation, s.dateCreation))::INT AS annee,
  (EXTRACT(YEAR FROM COALESCE(s.dateActualisation, s.dateCreation))::INT * 100
   + EXTRACT(MONTH FROM COALESCE(s.dateActualisation, s.dateCreation))::INT)::INT AS mois_yyyymm,
  EXTRACT(QUARTER FROM COALESCE(s.dateActualisation, s.dateCreation))::INT AS trimestre,

  LOWER(COALESCE(s.competences_labels_txt, ''))   AS competences_txt,
  LOWER(COALESCE(s.langues_txt, ''))             AS langues_txt,
  LOWER(COALESCE(s.formations_domaines_txt, '')) AS formations_txt,

  LOWER(COALESCE(q.qualites_txt, ''))              AS qualites_txt,
  LOWER(COALESCE(sc.salaire_complements_txt, ''))  AS salaire_complements_txt,

  now() AS refreshed_at
FROM ft.silver_offres_flat s
LEFT JOIN q  ON q.offre_id  = s.offre_id
LEFT JOIN sc ON sc.offre_id = s.offre_id;
"""

INSERT_DIM_QUALITES = """
TRUNCATE TABLE gold.offres_qualites, gold.dim_qualite_pro;


INSERT INTO gold.dim_qualite_pro (libelle, description)
SELECT DISTINCT
  libelle,
  COALESCE(description, '')
FROM ft.silver_offres_qualites
WHERE libelle IS NOT NULL
  AND libelle <> '';

INSERT INTO gold.offres_qualites (offre_id, qualite_id)
SELECT
  q.offre_id,
  d.qualite_id
FROM ft.silver_offres_qualites q
JOIN gold.dim_qualite_pro d
  ON d.libelle = q.libelle
 AND COALESCE(d.description, '') = COALESCE(q.description, '');
"""

INSERT_DIM_SALAIRE_COMPLEMENTS = """
TRUNCATE TABLE gold.offres_salaire_complements, gold.dim_salaire_complement;


-- Un seul libellé par code (on prend arbitrairement MAX(libelle))
INSERT INTO gold.dim_salaire_complement (code, libelle)
SELECT
  code,
  MAX(libelle) AS libelle
FROM ft.silver_offres_salaire_complements
WHERE (code IS NOT NULL AND code <> '')
   OR (libelle IS NOT NULL AND libelle <> '')
GROUP BY code;

INSERT INTO gold.offres_salaire_complements (offre_id, complement_code)
SELECT
  c.offre_id,
  d.code
FROM ft.silver_offres_salaire_complements c
JOIN gold.dim_salaire_complement d
  ON d.code = c.code;
"""

INDEXES = """
-- Métier
CREATE INDEX IF NOT EXISTS ix_gold_offres_romeCode        ON gold.offres(romeCode);
CREATE INDEX IF NOT EXISTS ix_gold_offres_romeLibelle     ON gold.offres(romeLibelle);
CREATE INDEX IF NOT EXISTS ix_gold_offres_appellation     ON gold.offres(appellationlibelle);

-- Géographie
CREATE INDEX IF NOT EXISTS ix_gold_offres_dept_std        ON gold.offres(dept_std);
CREATE INDEX IF NOT EXISTS ix_gold_offres_ville_std       ON gold.offres(ville_std);
CREATE INDEX IF NOT EXISTS ix_gold_offres_insee           ON gold.offres(insee_commune);

-- Temps
CREATE INDEX IF NOT EXISTS ix_gold_offres_annee           ON gold.offres(annee);
CREATE INDEX IF NOT EXISTS ix_gold_offres_mois            ON gold.offres(mois_yyyymm);

-- Salaire
CREATE INDEX IF NOT EXISTS ix_gold_offres_salaire_mid     ON gold.offres(salaire_mid_an);

-- Domaines / textes (pour filtres simples ou ILIKE)
CREATE INDEX IF NOT EXISTS ix_gold_offres_formations_txt  ON gold.offres(formations_txt);
CREATE INDEX IF NOT EXISTS ix_gold_offres_qualites_txt    ON gold.offres(qualites_txt);
CREATE INDEX IF NOT EXISTS ix_gold_offres_competences_txt ON gold.offres(competences_txt);
"""

def main():
    eng = get_pg_engine()
    with eng.begin() as conn:
        conn.execute(text(DDL))
        conn.execute(text(FKS))
        conn.execute(text(INSERT_OFFRES))
        conn.execute(text(INSERT_DIM_QUALITES))
        conn.execute(text(INSERT_DIM_SALAIRE_COMPLEMENTS))
        conn.execute(text(INDEXES))
    log.info("✅ gold.offres + dimensions qualités / compléments + quality_score_global rafraîchies")

if __name__ == "__main__":
    main()
