import logging
import sys
from pathlib import Path

# Assure les imports locaux lorsque lancé via chemin absolu
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

logging.basicConfig(level="INFO", format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("etl_francetravail")


def run_all():
    """Exécute l'enchaînement Bronze -> Silver -> Gold."""
    log.info("[ETL] Démarrage pipeline France Travail (bronze → silver → gold)")

    # # Bronze
    # try:
    #     import ft_bronze_etl
    #     log.info("[ETL] Bronze…")
    #     ft_bronze_etl.main()
    #     log.info("[ETL] Bronze OK")
    # except Exception:
    #     log.exception("[ETL] Bronze FAILED")
    #     raise

    # Silver
    try:
        import ft_silver_etl
        log.info("[ETL] Silver…")
        ft_silver_etl.main()
        log.info("[ETL] Silver OK")
    except Exception:
        log.exception("[ETL] Silver FAILED")
        raise

    try:
        import ft_gold_etl
        log.info("[ETL] Gold…")
        ft_gold_etl.main()
        log.info("[ETL] Gold OK")
    except Exception:
        log.exception("[ETL] Gold FAILED")
        raise

    log.info("[ETL] Pipeline terminé ✅")


if __name__ == "__main__":
    run_all()
