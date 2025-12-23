import logging
from sqlalchemy import text
from connect_postgres import get_pg_engine

log = logging.getLogger("build_offres_app")
logging.basicConfig(level="INFO", format="%(asctime)s %(levelname)s %(message)s")


DDL = """
CREATE TABLE IF NOT EXISTS offres (
  id           BIGSERIAL PRIMARY KEY,
  offre_id     TEXT,

  titre        TEXT,
  description  TEXT,
  lieu         TEXT,
  contrat      TEXT,
  remuneration TEXT,
  teletravail  TEXT,
  horaires     TEXT,
  etudes       TEXT,
  date_pub     TIMESTAMPTZ,
  secteur      TEXT,

  lat          DOUBLE PRECISION,
  lng          DOUBLE PRECISION,
  entreprise   TEXT,
  temperature  DOUBLE PRECISION,
  details      TEXT
);
"""


REFRESH_SQL = """
TRUNCATE TABLE offres;

INSERT INTO offres (
  offre_id,
  titre,
  description,
  lieu,
  contrat,
  remuneration,
  teletravail,
  horaires,
  etudes,
  date_pub,
  secteur,
  lat,
  lng,
  entreprise,
  temperature,
  details
)
SELECT
  s.offre_id,
  s.intitule AS titre,
  s.description,
  -- Exemple simple de libellé : "Ville - Dept"
  TRIM(
    CONCAT(
      COALESCE(s.ville_std, ''),
      CASE WHEN s.ville_std IS NOT NULL AND s.dept_std IS NOT NULL THEN ' - ' ELSE '' END,
      COALESCE(s.dept_std, '')
    )
  ) AS lieu,
  COALESCE(s.typeContratLibelle, s.typeContrat, s.natureContrat) AS contrat,
  s.salaire_libelle AS remuneration,
  NULL::text AS teletravail,
  s.dureeTravailLibelle AS horaires,
  NULL::text AS etudes,
  COALESCE(s.dateActualisation, s.dateCreation) AS date_pub,
  s.romeLibelle AS secteur,
  s.latitude AS lat,
  s.longitude AS lng,
  s.entreprise_nom AS entreprise,
  NULL::double precision AS temperature,
  s.description AS details
FROM ft.silver_offres_flat s;
"""


def main():
    eng = get_pg_engine()
    with eng.begin() as conn:
        conn.execute(text(DDL))
        conn.execute(text(REFRESH_SQL))
    log.info("Table d'application 'offres' rafraîchie depuis ft.silver_offres_flat ✅")


if __name__ == "__main__":
    main()

