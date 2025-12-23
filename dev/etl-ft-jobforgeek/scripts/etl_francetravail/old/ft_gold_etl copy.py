from __future__ import annotations

import logging
from sqlalchemy import text

from connect_postgres import get_pg_engine

LOG_LEVEL = "INFO"
logging.basicConfig(level=LOG_LEVEL, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("ft_gold_etl")

SILVER_SCHEMA = "ft"
SILVER_OFFRES = f"{SILVER_SCHEMA}.silver_ft_offres"


def ensure_tables(conn) -> None:
    conn.execute(text("CREATE SCHEMA IF NOT EXISTS gold;"))

    conn.execute(
        text(
            """
        CREATE TABLE IF NOT EXISTS gold.offre (
            offer_id BIGINT PRIMARY KEY,
            title TEXT,
            description TEXT,
            rome_code TEXT,
            rome_libelle TEXT,
            appellation_libelle TEXT,
            type_contrat_code TEXT,
            nature_contrat_code TEXT,
            secteur_activite_code TEXT,
            secteur_activite_label TEXT,
            code_naf TEXT,
            postal_code TEXT,
            code_insee TEXT,
            latitude DOUBLE PRECISION,
            longitude DOUBLE PRECISION,
            teletravail BOOLEAN,
            accessible_th BOOLEAN,
            alternance BOOLEAN,
            offres_manque_candidats BOOLEAN,
            duree_travail_libelle_converti TEXT,
            temps_plein BOOLEAN,
            salaire_min NUMERIC(12,2),
            salaire_max NUMERIC(12,2),
            salaire_libelle TEXT,
            experience_exige TEXT,
            experience_libelle TEXT,
            qualification_code TEXT,
            qualification_libelle TEXT,
            deplacement_code TEXT,
            deplacement_libelle TEXT,
            date_pub_timestamp TIMESTAMPTZ,
            date_actualisation TIMESTAMPTZ,
            departement TEXT,
            ville TEXT,
            url_origine TEXT,
            nb_langues INTEGER,
            nb_permis INTEGER,
            nb_competences INTEGER,
            nb_qualites INTEGER,
            nb_salaire_complements INTEGER,
            nb_formations INTEGER,
            nb_partenaires INTEGER,
            search_keywords TEXT,
            quality_score NUMERIC(5,2),
            gold_loaded_at TIMESTAMPTZ DEFAULT now()
        );
        CREATE INDEX IF NOT EXISTS ix_gold_offre_rome ON gold.offre(rome_code);
        CREATE INDEX IF NOT EXISTS ix_gold_offre_date ON gold.offre(date_pub_timestamp DESC);
        CREATE INDEX IF NOT EXISTS ix_gold_offre_search ON gold.offre USING gin (to_tsvector('simple', search_keywords));
        """
        )
    )

    # conn.execute(
    #     text(
    #         """
    #     CREATE TABLE IF NOT EXISTS gold.offre_score (
    #         offer_id BIGINT PRIMARY KEY REFERENCES gold.offre(offer_id) ON DELETE CASCADE,
    #         score_global NUMERIC(5,2),
    #         score_salaire NUMERIC(5,2),
    #         score_localisation NUMERIC(5,2),
    #         score_contrat NUMERIC(5,2),
    #         score_formation NUMERIC(5,2),
    #         score_experience NUMERIC(5,2),
    #         score_description NUMERIC(5,2),
    #         score_contact NUMERIC(5,2),
    #         notes TEXT
    #     );
    #     """
    #     )
    # )


def truncate_gold(conn) -> None:
    conn.execute(text("TRUNCATE TABLE gold.offre_score, gold.offre;"))


def insert_gold_offre(conn) -> None:
    sql = f"""
    WITH counts AS (
        SELECT
            o.offer_id,
            COALESCE(l.nb_langues, 0) AS nb_langues,
            COALESCE(p.nb_permis, 0) AS nb_permis,
            COALESCE(c.nb_competences, 0) AS nb_competences,
            COALESCE(q.nb_qualites, 0) AS nb_qualites,
            COALESCE(sc.nb_salaires, 0) AS nb_salaire_complements,
            COALESCE(f.nb_formations, 0) AS nb_formations,
            COALESCE(pa.nb_partenaires, 0) AS nb_partenaires
        FROM {SILVER_OFFRES} o
        LEFT JOIN (
            SELECT offer_id, COUNT(*) AS nb_langues FROM ft.silver_offre_langue GROUP BY offer_id
        ) l ON l.offer_id = o.offer_id
        LEFT JOIN (
            SELECT offer_id, COUNT(*) AS nb_permis FROM ft.silver_offre_permis GROUP BY offer_id
        ) p ON p.offer_id = o.offer_id
        LEFT JOIN (
            SELECT offer_id, COUNT(*) AS nb_competences FROM ft.silver_offre_competence GROUP BY offer_id
        ) c ON c.offer_id = o.offer_id
        LEFT JOIN (
            SELECT offer_id, COUNT(*) AS nb_qualites FROM ft.silver_offre_qualite GROUP BY offer_id
        ) q ON q.offer_id = o.offer_id
        LEFT JOIN (
            SELECT offer_id, COUNT(*) AS nb_salaires FROM ft.silver_offre_salaire_complement GROUP BY offer_id
        ) sc ON sc.offer_id = o.offer_id
        LEFT JOIN (
            SELECT offer_id, COUNT(*) AS nb_formations FROM ft.silver_offre_formation GROUP BY offer_id
        ) f ON f.offer_id = o.offer_id
        LEFT JOIN (
            SELECT offer_id, COUNT(*) AS nb_partenaires FROM ft.silver_offre_partenaire GROUP BY offer_id
        ) pa ON pa.offer_id = o.offer_id
    ),
    prepared AS (
        SELECT
            o.*,
            cnt.nb_langues,
            cnt.nb_permis,
            cnt.nb_competences,
            cnt.nb_qualites,
            cnt.nb_salaire_complements,
            cnt.nb_formations,
            cnt.nb_partenaires,
            dsa.libelle AS secteur_activite_libelle,
            translate(
                lower(
                    concat_ws(
                        ' ',
                        o.rome_code,
                        o.rome_libelle,
                        o.appellation_libelle,
                        COALESCE(dsa.libelle, ''),
                        o.secteur_activite_code,
                        o.code_naf,
                        o.type_contrat_code,
                        o.nature_contrat_code,
                        o.title
                    )
                ),
                'àâäéèêëîïôöûüùç',
                'aaaeeeeiioouuuc'
            ) AS keywords_raw,
            CASE
                WHEN LOWER(COALESCE(o.duree_travail_libelle_converti, '')) LIKE 'temps plein%%' THEN TRUE
                WHEN LOWER(COALESCE(o.duree_travail_libelle_converti, '')) LIKE 'temps partiel%%' THEN FALSE
                ELSE NULL
            END AS temps_plein_flag,
            CASE
                WHEN o.salaire_min IS NOT NULL AND o.salaire_max IS NOT NULL AND o.salaire_min > 0 AND o.salaire_max >= o.salaire_min THEN o.salaire_min
                ELSE NULL
            END AS sal_min_clean,
            CASE
                WHEN o.salaire_min IS NOT NULL AND o.salaire_max IS NOT NULL AND o.salaire_min > 0 AND o.salaire_max >= o.salaire_min THEN o.salaire_max
                ELSE NULL
            END AS sal_max_clean
        FROM {SILVER_OFFRES} o
        LEFT JOIN counts cnt ON cnt.offer_id = o.offer_id
        LEFT JOIN ft.dim_secteur_activite dsa ON dsa.code = o.secteur_activite_code
    )
    INSERT INTO gold.offre (
        offer_id,
        title,
        description,
        rome_code,
        rome_libelle,
        appellation_libelle,
        type_contrat_code,
        nature_contrat_code,
        secteur_activite_code,
        secteur_activite_label,
        code_naf,
        postal_code,
        code_insee,
        latitude,
        longitude,
        teletravail,
        accessible_th,
        alternance,
        offres_manque_candidats,
        duree_travail_libelle_converti,
        temps_plein,
        salaire_min,
        salaire_max,
        salaire_libelle,
        experience_exige,
        experience_libelle,
        qualification_code,
        qualification_libelle,
        deplacement_code,
        deplacement_libelle,
        date_pub_timestamp,
        date_actualisation,
        departement,
        ville,
        url_origine,
        nb_langues,
        nb_permis,
        nb_competences,
        nb_qualites,
        nb_salaire_complements,
        nb_formations,
        nb_partenaires,
        search_keywords,
        NULL AS quality_score
    )
    SELECT
        offer_id,
        title,
        description,
        rome_code,
        rome_libelle,
        appellation_libelle,
        type_contrat_code,
        nature_contrat_code,
        secteur_activite_code,
        secteur_activite_libelle,
        code_naf,
        postal_code,
        code_insee,
        latitude,
        longitude,
        teletravail,
        accessible_th,
        alternance,
        offres_manque_candidats,
        duree_travail_libelle_converti,
        temps_plein_flag,
        sal_min_clean,
        sal_max_clean,
        salaire_libelle,
        experience_exige,
        experience_libelle,
        qualification_code,
        qualification_libelle,
        deplacement_code,
        deplacement_libelle,
        date_pub_timestamp,
        date_actualisation,
        departement,
        ville,
        url_origine,
        nb_langues,
        nb_permis,
        nb_competences,
        nb_qualites,
        nb_salaire_complements,
        nb_formations,
        nb_partenaires,
        regexp_replace(
            translate(
                lower(
                    concat_ws(
                        ' ',
                        o.rome_code,
                        o.rome_libelle,
                        o.appellation_libelle,
                        COALESCE(dsa.libelle, ''),
                        o.secteur_activite_code,
                        o.code_naf,
                        o.type_contrat_code,
                        o.nature_contrat_code,
                        o.title
                    )
                ),
                'àâäéèêëîïôöûüùç',
                'aaaeeeeiioouuuc'
            ),
            '[^a-z0-9]+',
            ' ',
            'g'
        ) AS search_keywords,
        NULL AS quality_score
    FROM prepared;
    """
    conn.execute(text(sql))


def insert_scores(conn) -> None:
    sql = """
        WITH scored AS (
            SELECT
                g.offer_id,
                CASE
                    WHEN g.salaire_min IS NOT NULL AND g.salaire_max IS NOT NULL THEN 1.0
                    WHEN g.salaire_libelle IS NOT NULL THEN 0.5
                    ELSE 0.0
                END AS score_salaire,
                CASE
                    WHEN g.code_insee IS NOT NULL OR (g.latitude IS NOT NULL AND g.longitude IS NOT NULL) THEN 1.0
                    WHEN g.postal_code IS NOT NULL OR g.ville IS NOT NULL THEN 0.5
                    ELSE 0.0
                END AS score_localisation,
                CASE
                    WHEN g.type_contrat_code IS NOT NULL AND g.nature_contrat_code IS NOT NULL THEN 1.0
                    WHEN g.type_contrat_code IS NOT NULL THEN 0.5
                    ELSE 0.0
                END AS score_contrat,
                CASE
                    WHEN g.nb_formations > 0 THEN 1.0
                    ELSE 0.0
                END AS score_formation,
                CASE
                    WHEN g.experience_exige IS NOT NULL OR g.experience_libelle IS NOT NULL THEN 1.0
                    ELSE 0.0
                END AS score_experience,
                CASE
                    WHEN length(COALESCE(g.description, '')) >= 500 THEN 1.0
                    WHEN length(COALESCE(g.description, '')) >= 100 THEN 0.5
                    ELSE 0.0
                END AS score_description,
                CASE
                    WHEN g.url_origine IS NOT NULL THEN 1.0
                    ELSE 0.0
                END AS score_contact
            FROM gold.offre g
        )
        INSERT INTO gold.offre_score (
            offer_id,
            score_global,
            score_salaire,
            score_localisation,
            score_contrat,
            score_formation,
            score_experience,
            score_description,
            score_contact,
            notes
        )
        SELECT
            offer_id,
            ROUND( (score_salaire + score_localisation + score_contrat + score_formation + score_experience + score_description + score_contact) / 7.0, 2) AS score_global,
            score_salaire,
            score_localisation,
            score_contrat,
            score_formation,
            score_experience,
            score_description,
            score_contact,
            NULL AS notes
        FROM scored;
        UPDATE gold.offre o
        SET quality_score = s.score_global
        FROM gold.offre_score s
        WHERE s.offer_id = o.offer_id;
    """
    conn.execute(text("TRUNCATE TABLE gold.offre_score;"))
    conn.execute(text(sql))


def main() -> None:
    engine = get_pg_engine()
    with engine.begin() as conn:
        log.info("Création tables gold…")
        ensure_tables(conn)
        log.info("Reset gold…")
        truncate_gold(conn)
        log.info("Insertion gold.offre…")
        insert_gold_offre(conn)
        log.info("Insertion gold.offre_score…")
        insert_scores(conn)
        # Expose quality_score directement dans gold.offre
        conn.execute(
            text(
                """
                UPDATE gold.offre o
                SET quality_score = s.score_global
                FROM gold.offre_score s
                WHERE s.offer_id = o.offer_id;
                """
            )
        )
        # Droits lecture pour jobuser
        conn.execute(text("GRANT USAGE ON SCHEMA gold TO jobuser;"))
        conn.execute(text("GRANT SELECT ON ALL TABLES IN SCHEMA gold TO jobuser;"))
        conn.execute(
            text(
                "ALTER DEFAULT PRIVILEGES IN SCHEMA gold GRANT SELECT ON TABLES TO jobuser;"
            )
        )
    log.info("Gold ETL terminé ✅")


if __name__ == "__main__":
    main()
