from __future__ import annotations

import logging
import os
from sqlalchemy import text

from connect_postgres import get_pg_engine

LOG_LEVEL = "INFO"
logging.basicConfig(level=LOG_LEVEL, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("ft_gold_etl")

SILVER_SCHEMA = os.getenv("PG_SCHEMA_SILVER", "ft_silver")
SILVER_OFFRES = f"{SILVER_SCHEMA}.silver_ft_offres"
SILVER_OFFRE_LANGUE = f"{SILVER_SCHEMA}.silver_offre_langue"
SILVER_OFFRE_PERMIS = f"{SILVER_SCHEMA}.silver_offre_permis"
SILVER_OFFRE_COMPETENCE = f"{SILVER_SCHEMA}.silver_offre_competence"
SILVER_OFFRE_QUALITE = f"{SILVER_SCHEMA}.silver_offre_qualite"
SILVER_OFFRE_SALAIRE = f"{SILVER_SCHEMA}.silver_offre_salaire_complement"
SILVER_OFFRE_FORMATION = f"{SILVER_SCHEMA}.silver_offre_formation"
SILVER_OFFRE_PARTENAIRE = f"{SILVER_SCHEMA}.silver_offre_partenaire"
GOLD_SCHEMA = os.getenv("PG_SCHEMA_GOLD", "ft_gold")
GOLD_OFFRE = f"{GOLD_SCHEMA}.offre"
GOLD_OFFRE_SCORE = f"{GOLD_SCHEMA}.offre_score"


def ensure_tables(conn) -> None:
    conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {GOLD_SCHEMA};"))

    conn.execute(
        text(
            f"""
        CREATE TABLE IF NOT EXISTS {GOLD_OFFRE} (
            offer_id TEXT PRIMARY KEY,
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
            salaire_commentaire TEXT,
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
            entreprise_nom TEXT,
            entreprise_description TEXT,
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
        CREATE INDEX IF NOT EXISTS ix_gold_offre_rome ON {GOLD_OFFRE}(rome_code);
        CREATE INDEX IF NOT EXISTS ix_gold_offre_date ON {GOLD_OFFRE}(date_pub_timestamp DESC);
        CREATE INDEX IF NOT EXISTS ix_gold_offre_search ON {GOLD_OFFRE} USING gin (to_tsvector('simple', search_keywords));
        ALTER TABLE {GOLD_OFFRE}
            ADD COLUMN IF NOT EXISTS competences_txt TEXT,
            ADD COLUMN IF NOT EXISTS langues_txt TEXT,
            ADD COLUMN IF NOT EXISTS formations_txt TEXT,
            ADD COLUMN IF NOT EXISTS qualites_txt TEXT,
            ADD COLUMN IF NOT EXISTS salaire_complements_txt TEXT;
        """
        )
    )

    conn.execute(
        text(
            f"""
        CREATE TABLE IF NOT EXISTS {GOLD_OFFRE_SCORE} (
            offer_id TEXT PRIMARY KEY REFERENCES {GOLD_OFFRE}(offer_id) ON DELETE CASCADE,
            score_global NUMERIC(5,2),
            score_salaire NUMERIC(5,2),
            score_localisation NUMERIC(5,2),
            score_contrat NUMERIC(5,2),
            score_formation NUMERIC(5,2),
            score_experience NUMERIC(5,2),
            score_description NUMERIC(5,2),
            score_contact NUMERIC(5,2),
            notes TEXT
        );
        """
        )
    )


def truncate_gold(conn) -> None:
    conn.execute(text(f"TRUNCATE TABLE {GOLD_OFFRE_SCORE}, {GOLD_OFFRE};"))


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
            SELECT offer_id, COUNT(*) AS nb_langues FROM {SILVER_OFFRE_LANGUE} GROUP BY offer_id
        ) l ON l.offer_id = o.offer_id
        LEFT JOIN (
            SELECT offer_id, COUNT(*) AS nb_permis FROM {SILVER_OFFRE_PERMIS} GROUP BY offer_id
        ) p ON p.offer_id = o.offer_id
        LEFT JOIN (
            SELECT offer_id, COUNT(*) AS nb_competences FROM {SILVER_OFFRE_COMPETENCE} GROUP BY offer_id
        ) c ON c.offer_id = o.offer_id
        LEFT JOIN (
            SELECT offer_id, COUNT(*) AS nb_qualites FROM {SILVER_OFFRE_QUALITE} GROUP BY offer_id
        ) q ON q.offer_id = o.offer_id
        LEFT JOIN (
            SELECT offer_id, COUNT(*) AS nb_salaires FROM {SILVER_OFFRE_SALAIRE} GROUP BY offer_id
        ) sc ON sc.offer_id = o.offer_id
        LEFT JOIN (
            SELECT offer_id, COUNT(*) AS nb_formations FROM {SILVER_OFFRE_FORMATION} GROUP BY offer_id
        ) f ON f.offer_id = o.offer_id
        LEFT JOIN (
            SELECT offer_id, COUNT(*) AS nb_partenaires FROM {SILVER_OFFRE_PARTENAIRE} GROUP BY offer_id
        ) pa ON pa.offer_id = o.offer_id
    ),
    competences AS (
        SELECT
            soc.offer_id,
            STRING_AGG(
                DISTINCT LOWER(TRIM(dc.libelle)),
                '; ' ORDER BY LOWER(TRIM(dc.libelle))
            ) AS competences_txt
        FROM {SILVER_OFFRE_COMPETENCE} soc
        JOIN ft.dim_competence dc ON dc.competence_id = soc.competence_id
        WHERE dc.libelle IS NOT NULL AND dc.libelle <> ''
        GROUP BY soc.offer_id
    ),
    langues AS (
        SELECT
            sol.offer_id,
            STRING_AGG(
                DISTINCT LOWER(TRIM(sol.langue_libelle)),
                '; ' ORDER BY LOWER(TRIM(sol.langue_libelle))
            ) AS langues_txt
        FROM {SILVER_OFFRE_LANGUE} sol
        WHERE sol.langue_libelle IS NOT NULL AND sol.langue_libelle <> ''
        GROUP BY sol.offer_id
    ),
    formations AS (
        SELECT
            sof.offer_id,
            STRING_AGG(
                DISTINCT LOWER(TRIM(sof.domaine_libelle)),
                '; ' ORDER BY LOWER(TRIM(sof.domaine_libelle))
            ) AS formations_txt
        FROM {SILVER_OFFRE_FORMATION} sof
        WHERE sof.domaine_libelle IS NOT NULL AND sof.domaine_libelle <> ''
        GROUP BY sof.offer_id
    ),
    qualites AS (
        SELECT
            soq.offer_id,
            STRING_AGG(
                DISTINCT LOWER(TRIM(dqp.libelle)),
                '; ' ORDER BY LOWER(TRIM(dqp.libelle))
            ) AS qualites_txt
        FROM {SILVER_OFFRE_QUALITE} soq
        JOIN ft.dim_qualite_professionnelle dqp ON dqp.qualite_id = soq.qualite_id
        WHERE dqp.libelle IS NOT NULL AND dqp.libelle <> ''
        GROUP BY soq.offer_id
    ),
    salaires_complements AS (
        SELECT
            ssc.offer_id,
            STRING_AGG(
                DISTINCT LOWER(TRIM(COALESCE(dsc.libelle, ssc.code))),
                '; ' ORDER BY LOWER(TRIM(COALESCE(dsc.libelle, ssc.code)))
            ) AS salaire_complements_txt
        FROM {SILVER_OFFRE_SALAIRE} ssc
        LEFT JOIN ft.dim_salaire_complement dsc ON dsc.code = ssc.code
        WHERE COALESCE(dsc.libelle, ssc.code) IS NOT NULL AND COALESCE(dsc.libelle, ssc.code) <> ''
        GROUP BY ssc.offer_id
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
            COALESCE(comp.competences_txt, '') AS competences_txt,
            COALESCE(lang.langues_txt, '') AS langues_txt,
            COALESCE(form.formations_txt, '') AS formations_txt,
            COALESCE(qal.qualites_txt, '') AS qualites_txt,
            COALESCE(sal.salaire_complements_txt, '') AS salaire_complements_txt,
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
        LEFT JOIN competences comp ON comp.offer_id = o.offer_id
        LEFT JOIN langues lang ON lang.offer_id = o.offer_id
        LEFT JOIN formations form ON form.offer_id = o.offer_id
        LEFT JOIN qualites qal ON qal.offer_id = o.offer_id
        LEFT JOIN salaires_complements sal ON sal.offer_id = o.offer_id
        LEFT JOIN ft.dim_secteur_activite dsa ON dsa.code = o.secteur_activite_code
    )
    INSERT INTO {GOLD_OFFRE} (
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
        salaire_commentaire,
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
        entreprise_nom,
        entreprise_description,
        url_origine,
        nb_langues,
        nb_permis,
        nb_competences,
        nb_qualites,
        nb_salaire_complements,
        nb_formations,
        nb_partenaires,
        search_keywords,
        quality_score,
        competences_txt,
        langues_txt,
        formations_txt,
        qualites_txt,
        salaire_complements_txt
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
        salaire_commentaire,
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
        entreprise_nom,
        entreprise_description,
        url_origine,
        nb_langues,
        nb_permis,
        nb_competences,
        nb_qualites,
        nb_salaire_complements,
        nb_formations,
        nb_partenaires,
        regexp_replace(keywords_raw, '[^a-z0-9]+', ' ', 'g') AS search_keywords_clean,
        NULL AS quality_score,
        competences_txt,
        langues_txt,
        formations_txt,
        qualites_txt,
        salaire_complements_txt
    FROM prepared;
    """
    conn.execute(text(sql))


def insert_scores(conn) -> None:
    sql = f"""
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
            FROM {GOLD_OFFRE} g
        )
    INSERT INTO {GOLD_OFFRE_SCORE} (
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
        UPDATE {GOLD_OFFRE} o
        SET quality_score = s.score_global
        FROM {GOLD_OFFRE_SCORE} s
        WHERE s.offer_id = o.offer_id;
    """
    conn.execute(text(f"TRUNCATE TABLE {GOLD_OFFRE_SCORE};"))
    conn.execute(text(sql))


def main() -> None:
    engine = get_pg_engine()
    with engine.begin() as conn:
        log.info("Création tables gold…")
        ensure_tables(conn)
        log.info("Reset gold…")
        truncate_gold(conn)
        log.info(f"Insertion {GOLD_OFFRE}…")
        insert_gold_offre(conn)
        log.info(f"Insertion {GOLD_OFFRE_SCORE}…")
        insert_scores(conn)
        # Expose quality_score directement dans gold.offre
        conn.execute(
            text(
                f"""
                UPDATE {GOLD_OFFRE} o
                SET quality_score = s.score_global
                FROM {GOLD_OFFRE_SCORE} s
                WHERE s.offer_id = o.offer_id;
                """
            )
        )
        # Droits lecture pour jobuser
        conn.execute(text(f"GRANT USAGE ON SCHEMA {GOLD_SCHEMA} TO jobuser;"))
        conn.execute(text(f"GRANT SELECT ON ALL TABLES IN SCHEMA {GOLD_SCHEMA} TO jobuser;"))
        conn.execute(text(f"ALTER DEFAULT PRIVILEGES IN SCHEMA {GOLD_SCHEMA} GRANT SELECT ON TABLES TO jobuser;"))
    log.info("Gold ETL terminé ✅")


if __name__ == "__main__":
    main()
