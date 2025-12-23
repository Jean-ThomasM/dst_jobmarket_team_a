import logging
from datetime import timedelta

from sqlalchemy import text

from connect_postgres import get_pg_engine


logging.basicConfig(level="INFO", format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("ft_remove_old_postgres")


SQL_DELETE_GOLD = """
DELETE FROM gold.offres g
USING ft.silver_offres_flat s
WHERE g.offre_id = s.offre_id
  AND COALESCE(s.dateActualisation, s.dateCreation)
        < (now() AT TIME ZONE 'UTC') - INTERVAL '30 days';
"""

SQL_DELETE_SILVER = """
DELETE FROM ft.silver_offres_flat s
WHERE COALESCE(s.dateActualisation, s.dateCreation)
        < (now() AT TIME ZONE 'UTC') - INTERVAL '30 days';
"""

SQL_DELETE_BRONZE = """
DELETE FROM ft.bronze_ft_offres_emplois b
WHERE COALESCE(b.dateActualisation, b.dateCreation)
        < (now() AT TIME ZONE 'UTC') - INTERVAL '30 days';
"""


def main() -> None:
    """
    Supprime les offres d'emploi "anciennes" dans Postgres:
    - critère: COALESCE(dateActualisation, dateCreation) < now() - 30 jours
    - ordre: GOLD -> SILVER -> BRONZE (BRONZE CASCADE sur ses enfants)
    """
    horizon_days = 30
    log.info("Suppression des offres plus anciennes que %s jours…", horizon_days)

    engine = get_pg_engine()
    with engine.begin() as conn:
        # GOLD: se base sur les dates de SILVER via un JOIN
        res_gold = conn.execute(text(SQL_DELETE_GOLD))
        deleted_gold = res_gold.rowcount or 0
        log.info("GOLD: %s lignes supprimées dans gold.offres", deleted_gold)

        # SILVER: dateActualisation/dateCreation de la table silver
        res_silver = conn.execute(text(SQL_DELETE_SILVER))
        deleted_silver = res_silver.rowcount or 0
        log.info("SILVER: %s lignes supprimées dans ft.silver_offres_flat", deleted_silver)

        # BRONZE: dateActualisation/dateCreation de la table bronze
        # Les tables enfants (competences/langues/formations) ont ON DELETE CASCADE.
        res_bronze = conn.execute(text(SQL_DELETE_BRONZE))
        deleted_bronze = res_bronze.rowcount or 0
        log.info("BRONZE: %s lignes supprimées dans ft.bronze_ft_offres_emplois", deleted_bronze)

    print(
        f"Suppression terminée (horizon={horizon_days} jours) : "
        f"gold={deleted_gold}, silver={deleted_silver}, bronze={deleted_bronze}"
    )


if __name__ == "__main__":
    main()

