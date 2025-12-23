# ingest-ft-jobforgeek/scripts/ft_bronze_etl.py
import os
import logging
from sqlalchemy import text
from connect_postgres import get_pg_engine


def reset_bronze(conn):
    # Vide la table parent + toutes les tables filles via CASCADE
    conn.execute(text("TRUNCATE TABLE ft.bronze_ft_offres_emplois CASCADE;"))


LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
logging.basicConfig(level=LOG_LEVEL, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("ft_bronze_etl")


def ensure_bronze_schema(conn):
    conn.execute(text("CREATE SCHEMA IF NOT EXISTS ft;"))

    # ----- Table parente (1 ligne / offre)
    conn.execute(
        text("""
        CREATE TABLE IF NOT EXISTS ft.bronze_ft_offres_emplois (
            id TEXT PRIMARY KEY,
            run_id TEXT,
            object_name TEXT,
            rome TEXT, dept TEXT, city TEXT,
            intitule TEXT, description TEXT,
            dateCreation timestamptz, dateActualisation timestamptz,
            typeContrat TEXT, typeContratLibelle TEXT, natureContrat TEXT,
            romeCode TEXT, romeLibelle TEXT, appellationlibelle TEXT,
            lieu_libelle TEXT, codePostal TEXT, commune TEXT, codeINSEE TEXT,
            latitude double precision, longitude double precision,
            entreprise_nom TEXT,
            dureeTravailLibelle TEXT, dureeTravailLibelleConverti TEXT,
            alternance boolean, accessibleTH boolean, offresManqueCandidats boolean,
            salaire_libelle TEXT, salaire_commentaire TEXT,
            url_origine TEXT,
            extras jsonb,
            raw_offer jsonb,
            inserted_at timestamptz DEFAULT now()
        );
    """)
    )

    # ----- Tables enfants (PK surrogate + FK + UNIQUE anti-doublons)
    conn.execute(
        text("""
        CREATE TABLE IF NOT EXISTS ft.bronze_ft_offres_competences (
            id BIGSERIAL PRIMARY KEY,
            id_offre TEXT NOT NULL REFERENCES ft.bronze_ft_offres_emplois(id) ON DELETE CASCADE,
            code TEXT, libelle TEXT, exigence TEXT
        );
    """)
    )
    conn.execute(
        text("""
        CREATE UNIQUE INDEX IF NOT EXISTS ux_comp_cols
        ON ft.bronze_ft_offres_competences(
            id_offre, COALESCE(code,''), COALESCE(libelle,''), COALESCE(exigence,'')
        );
    """)
    )

    conn.execute(
        text("""
        CREATE TABLE IF NOT EXISTS ft.bronze_ft_offres_langues (
            id BIGSERIAL PRIMARY KEY,
            id_offre TEXT NOT NULL REFERENCES ft.bronze_ft_offres_emplois(id) ON DELETE CASCADE,
            libelle TEXT, exigence TEXT
        );
    """)
    )
    conn.execute(
        text("""
        CREATE UNIQUE INDEX IF NOT EXISTS ux_lang_cols
        ON ft.bronze_ft_offres_langues(
            id_offre, COALESCE(libelle,''), COALESCE(exigence,'')
        );
    """)
    )

    conn.execute(
        text("""
        CREATE TABLE IF NOT EXISTS ft.bronze_ft_offres_formations (
            id BIGSERIAL PRIMARY KEY,
            id_offre TEXT NOT NULL REFERENCES ft.bronze_ft_offres_emplois(id) ON DELETE CASCADE,
            niveauLibelle TEXT, domaineLibelle TEXT, codeFormation TEXT, exigence TEXT
        );
    """)
    )
    conn.execute(
        text("""
        CREATE UNIQUE INDEX IF NOT EXISTS ux_form_cols
        ON ft.bronze_ft_offres_formations(
            id_offre,
            COALESCE(niveauLibelle,''),
            COALESCE(domaineLibelle,''),
            COALESCE(codeFormation,''),
            COALESCE(exigence,'')
        );
    """)
    )

    # Index utiles (non uniques)
    conn.execute(
        text(
            "CREATE INDEX IF NOT EXISTS ix_offres_rome ON ft.bronze_ft_offres_emplois(romeCode);"
        )
    )
    conn.execute(
        text(
            "CREATE INDEX IF NOT EXISTS ix_offres_date ON ft.bronze_ft_offres_emplois(dateActualisation DESC);"
        )
    )
    conn.execute(
        text(
            "CREATE INDEX IF NOT EXISTS ix_offres_insee ON ft.bronze_ft_offres_emplois(codeINSEE);"
        )
    )
    conn.execute(
        text(
            "CREATE INDEX IF NOT EXISTS ix_comp_code ON ft.bronze_ft_offres_competences(code);"
        )
    )



def upsert_offres_principales(conn):
    res = conn.execute(
        text("""
    WITH src AS (
      SELECT r.run_id, r.object_name, r.rome, r.dept, r.city,
             jsonb_array_elements(r.payload->'resultats') AS o
      FROM ft.raw_france_travail r
    )
    INSERT INTO ft.bronze_ft_offres_emplois AS t (
      id, run_id, object_name, rome, dept, city,
      intitule, description,
      dateCreation, dateActualisation,
      typeContrat, typeContratLibelle, natureContrat,
      romeCode, romeLibelle, appellationlibelle,
      lieu_libelle, codePostal, commune, codeINSEE,
      latitude, longitude,
      entreprise_nom,
      dureeTravailLibelle, dureeTravailLibelleConverti,
      alternance, accessibleTH, offresManqueCandidats,
      salaire_libelle, salaire_commentaire,
      url_origine, extras, raw_offer
    )
    SELECT
      o->>'id', run_id, object_name, rome, dept, city,
      o->>'intitule', o->>'description',
      NULLIF(o->>'dateCreation','')::timestamptz,
      NULLIF(o->>'dateActualisation','')::timestamptz,
      o->>'typeContrat', o->>'typeContratLibelle', o->>'natureContrat',
      o->>'romeCode', o->>'romeLibelle', o->>'appellationlibelle',
      o->'lieuTravail'->>'libelle',
      o->'lieuTravail'->>'codePostal',
      o->'lieuTravail'->>'commune',
      NULLIF(o->'lieuTravail'->>'codeINSEE',''),
      NULLIF(o->'lieuTravail'->>'latitude','')::double precision,
      NULLIF(o->'lieuTravail'->>'longitude','')::double precision,
      o->'entreprise'->>'nom',
      o->>'dureeTravailLibelle', o->>'dureeTravailLibelleConverti',
      (o->>'alternance')::boolean, (o->>'accessibleTH')::boolean, (o->>'offresManqueCandidats')::boolean,
      COALESCE(o->'salaire'->>'libelle', NULL),
      COALESCE(o->'salaire'->>'commentaire', NULL),
      o->'origineOffre'->>'urlOrigine',
      o - ARRAY['id','intitule','description','dateCreation','dateActualisation',
                'typeContrat','typeContratLibelle','natureContrat',
                'romeCode','romeLibelle','appellationlibelle',
                'lieuTravail','entreprise','dureeTravailLibelle','dureeTravailLibelleConverti',
                'alternance','accessibleTH','offresManqueCandidats','salaire','origineOffre'],
      o
    FROM src
    ON CONFLICT (id) DO UPDATE SET
      run_id = EXCLUDED.run_id,
      object_name = EXCLUDED.object_name,
      rome = EXCLUDED.rome, dept = EXCLUDED.dept, city = EXCLUDED.city,
      intitule = EXCLUDED.intitule, description = EXCLUDED.description,
      dateCreation = EXCLUDED.dateCreation,
      dateActualisation = EXCLUDED.dateActualisation,
      typeContrat = EXCLUDED.typeContrat, typeContratLibelle = EXCLUDED.typeContratLibelle,
      natureContrat = EXCLUDED.natureContrat,
      romeCode = EXCLUDED.romeCode, romeLibelle = EXCLUDED.romeLibelle,
      appellationlibelle = EXCLUDED.appellationlibelle,
      lieu_libelle = EXCLUDED.lieu_libelle, codePostal = EXCLUDED.codePostal,
      commune = EXCLUDED.commune, codeINSEE = EXCLUDED.codeINSEE,
      latitude = EXCLUDED.latitude, longitude = EXCLUDED.longitude,
      entreprise_nom = EXCLUDED.entreprise_nom,
      dureeTravailLibelle = EXCLUDED.dureeTravailLibelle,
      dureeTravailLibelleConverti = EXCLUDED.dureeTravailLibelleConverti,
      alternance = EXCLUDED.alternance, accessibleTH = EXCLUDED.accessibleTH,
      offresManqueCandidats = EXCLUDED.offresManqueCandidats,
      salaire_libelle = EXCLUDED.salaire_libelle, salaire_commentaire = EXCLUDED.salaire_commentaire,
      url_origine = EXCLUDED.url_origine,
      extras = EXCLUDED.extras, raw_offer = EXCLUDED.raw_offer
    WHERE COALESCE(t.dateActualisation, '0001-01-01'::timestamptz)
          < COALESCE(EXCLUDED.dateActualisation, EXCLUDED.dateCreation)
    RETURNING (xmax = 0) AS inserted;
    """)
    )
    rows = res.fetchall()
    inserted = sum(1 for r in rows if r.inserted)
    updated = len(rows) - inserted
    return inserted, updated


def load_tables_enfants(conn):
    counts = {}

    # COMPETENCES
    res = conn.execute(
        text("""
      INSERT INTO ft.bronze_ft_offres_competences (id_offre, code, libelle, exigence)
      SELECT DISTINCT
        o->>'id' AS id_offre,
        c->>'code' AS code,
        c->>'libelle' AS libelle,
        c->>'exigence' AS exigence
      FROM ft.raw_france_travail r,
           LATERAL jsonb_array_elements(r.payload->'resultats') o,
           LATERAL jsonb_array_elements(COALESCE(o->'competences','[]'::jsonb)) c
      ON CONFLICT DO NOTHING;
    """)
    )
    counts["competences"] = res.rowcount or 0

    # LANGUES
    res = conn.execute(
        text("""
      INSERT INTO ft.bronze_ft_offres_langues (id_offre, libelle, exigence)
      SELECT DISTINCT
        o->>'id' AS id_offre,
        l->>'libelle' AS libelle,
        l->>'exigence' AS exigence
      FROM ft.raw_france_travail r,
           LATERAL jsonb_array_elements(r.payload->'resultats') o,
           LATERAL jsonb_array_elements(COALESCE(o->'langues','[]'::jsonb)) l
      ON CONFLICT DO NOTHING;
    """)
    )
    counts["langues"] = res.rowcount or 0

    # FORMATIONS
    res = conn.execute(
        text("""
      INSERT INTO ft.bronze_ft_offres_formations (id_offre, niveauLibelle, domaineLibelle, codeFormation, exigence)
      SELECT DISTINCT
        o->>'id' AS id_offre,
        f->>'niveauLibelle' AS niveauLibelle,
        f->>'domaineLibelle' AS domaineLibelle,
        f->>'codeFormation' AS codeFormation,
        f->>'exigence' AS exigence
      FROM ft.raw_france_travail r,
           LATERAL jsonb_array_elements(r.payload->'resultats') o,
           LATERAL jsonb_array_elements(COALESCE(o->'formations','[]'::jsonb)) f
      ON CONFLICT DO NOTHING;
    """)
    )
    counts["formations"] = res.rowcount or 0

    return counts


def main():
    engine = get_pg_engine()
    try:
        with engine.begin() as conn:
            log.info("Ensuring schema & tables…")
            ensure_bronze_schema(conn)

            # --- image neuve : on vide bronze avant de recharger
            log.info("Reset bronze (truncate + cascade)…")
            reset_bronze(conn)

            log.info("Upserting offres…")
            ins, upd = upsert_offres_principales(conn)
            log.info("Offres → inserted=%s updated=%s", ins, upd)

            log.info("Loading child tables (idempotent)…")
            counts = load_tables_enfants(conn)
            log.info(
                "Children inserted: competences=%s, langues=%s, formations=%s",
                counts.get("competences", 0),
                counts.get("langues", 0),
                counts.get("formations", 0),
            )

        print(
            f"OK | offres inserted={ins} updated={upd} | "
            f"competences={counts.get('competences', 0)} "
            f"langues={counts.get('langues', 0)} "
            f"formations={counts.get('formations', 0)}"
        )
    except Exception as e:
        log.exception("BRONZE ETL FAILED ❌: %s", e)
        print(f"ERROR | {e}")
        raise


if __name__ == "__main__":
    main()
