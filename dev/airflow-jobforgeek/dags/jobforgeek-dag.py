from airflow import DAG
from airflow.providers.amazon.aws.hooks.s3 import S3Hook
from datetime import datetime
from airflow.utils.dates import days_ago
from airflow.operators.python import PythonOperator
from airflow.operators.dummy import DummyOperator
from airflow.providers.http.hooks.http import HttpHook
from airflow.hooks.base import BaseHook
from airflow.utils.task_group import TaskGroup
from airflow.exceptions import AirflowException

# AIRFLOW v >= 3.0
#from airflow.providers.standard.operators.bash import BashOperator




def call_api(conn_id: str, endpoint: str, api_method: str, endpoint_health: str = None):
    """
    Appelle une API via une connexion Airflow.

    Args:
        conn_id (str)        : Nom de la connexion Airflow
        endpoint (str)       : Endpoint de l'API
        api_method (str)     : Méthode HTTP (GET, POST, etc.)
        endpoint_health (str): Endpoint de l'api pour tester la santée
    """

    conn = BaseHook.get_connection(conn_id)
    hook = HttpHook(method=api_method, http_conn_id=conn_id)
    print(f"==> Conn ID    : {conn.conn_id}")

    result = {}

    # Vérification du code HTTP
    def check_http_response(resp, label):
        if resp.status_code < 200 or resp.status_code >= 300:
            raise AirflowException(
                f"===> ERREUR CODE RETOUR API: [{label}] API returned HTTP {resp.status_code}\n{resp.text}"
            )


    # Vérifie le contenu du JSON retourné par le job
    def check_job_result(json_data):
        if not isinstance(json_data, dict):
            return

        # Vérifie si json_data n’est pas un dictionnaire.
        # Si ce n’est pas un dict (ex. liste, chaîne de caractères…), la fonction ne fait rien et quitte avec return.
        # Cela évite les erreurs si le JSON renvoyé n’a pas la forme attendue.
        returncode = json_data.get("returncode", 0)

        # Échec si returncode != 0
        if returncode != 0:
            raise AirflowException(
                f"===> ERREUR CODE RETOUR : Job failed (returncode={returncode}):\n"
                f"===> AFFICHAGE ERREUR: {json_data.get('stderr', '')}"
            )

        # Si returncode == 0 → stderr est ignoré (considéré comme log)
        return



# ====================================================
# Vérification api endpoint /health-api (test si l'api est en bonne santée côté pod) (si fourni)
# ====================================================
    if endpoint_health:
        health_resp = hook.run(endpoint=endpoint_health) # execute la requete api pour la santée

        print(f"==> Requête santé API : {api_method} http://{conn.host}:{conn.port}/{endpoint_health}")
        print(f"==> Return code       : {health_resp.status_code}")
        print(health_resp.text)

        # Faire échouer si health != 200
        check_http_response(health_resp, "health-check")

        try:
            result["health"] = health_resp.json()
        except Exception:
            result["health"] = {"===> réponse api en erreur": health_resp.text}


# ====================================================
# Vérification api endpoint passé en paramètre par chaque task
# ====================================================
    main_resp = hook.run(endpoint=endpoint)

    print(f"==> Requête API : {api_method} http://{conn.host}:{conn.port}/{endpoint}")
    print(f"==> Return code : {main_resp.status_code}")
    print(main_resp.text)

    # Faire échouer si HTTP != 200
    check_http_response(main_resp, "main-call")

    # Lecture JSON du job
    try:
        data = main_resp.json()
    except Exception:
        raise AirflowException("===> API returned HTTP 200 but response is not JSON")

    result["data"] = data

    # Faire échouer si job interne renvoie stderr ou returncode != 0
    check_job_result(data)

    return result



# ====================================================
# Définition du dag
# ====================================================

with DAG(
    dag_id="jobforgeek-dag",
    tags=["jobforgeek", "jobforgeek-ingest", "jobforgeek-minio", "jobforgeek-etl"],
    schedule_interval=None,
    default_args={
        "owner": "airflow",
        "start_date": days_ago(0, minute=1),
    },
    catchup=False,
) as my_dag:

    # ---------------------------------------------------------------------
    # GROUPE CONTENEUR INGESTION
    # ---------------------------------------------------------------------
    with TaskGroup("group_INGEST") as group_INGEST:
        task_run_ingest_villedereve = PythonOperator(
            task_id="task_run_ingest_villedereve",
            python_callable=call_api,
            op_kwargs={
                "conn_id": "conn_ingest_api_villedereve",
                "endpoint": "run-ingest-villedereve",
                "endpoint_health": "health-api",
                "api_method": "POST"
            }
        )

        task_run_ingest_villedereve_city = PythonOperator(
            task_id="task_run_ingest_villedereve_city",
            python_callable=call_api,
            op_kwargs={
                "conn_id": "conn_ingest_api_villedereve",
                "endpoint": "run-ingest-villedereve-city",
                "endpoint_health": "health-api",
                "api_method": "POST"
            }
        )

        task_run_ingest_francetravail = PythonOperator(
            task_id="task_run_ingest_francetravail",
            python_callable=call_api,
            op_kwargs={
                "conn_id": "conn_ingest_api_francetravail",
                "endpoint": "run-ingest-francetravail",
                "endpoint_health": "health-api",
                "api_method": "POST"
            }
        )


    # ---------------------------------------------------------------------
    # GROUPE CONTENEUR ETL
    # ---------------------------------------------------------------------
    with TaskGroup("group_ETL") as group_ETL:
        task_run_etl_villedereve = PythonOperator(
            task_id="task_run_etl_villedereve",
            python_callable=call_api,
            op_kwargs={
                "conn_id": "conn_etl_api_villedereve",
                "endpoint": "run-etl-villedereve",
                "endpoint_health": "health-api",
                "api_method": "POST"
            }
        )

        task_run_etl_villedereve_city_score = PythonOperator(
            task_id="task_run_etl_villedereve_city_score",
            python_callable=call_api,
            op_kwargs={
                "conn_id": "conn_etl_api_villedereve",
                "endpoint": "run-etl-villedereve-city-score",
                "endpoint_health": "health-api",
                "api_method": "POST"
            }
        )

        task_run_load_postgres_francetravail = PythonOperator(
            task_id="task_run_load_postgres_francetravail",
            python_callable=call_api,
            op_kwargs={
                "conn_id": "conn_etl_api_francetravail",
                "endpoint": "run-load-postgres-francetravail",
                "endpoint_health": "health-api",
                "api_method": "POST"
            }
        )

        #  task_run_load_postgres_francetravail avant task_run_etl_francetravail
        task_run_etl_francetravail = PythonOperator(
            task_id="task_run_etl_francetravail",
            python_callable=call_api,
            op_kwargs={
                "conn_id": "conn_etl_api_francetravail",
                "endpoint": "run-etl-francetravail",
                "endpoint_health": "health-api",
                "api_method": "POST"
            }
        )

        # tache de fin etl
        end_etl_task = DummyOperator(task_id='end_etl_task')


    # ---------------------------------------------------------------------
    # GROUPE CLEAN BASE
    # ---------------------------------------------------------------------

    with TaskGroup("group_CLEAN_BASE") as group_CLEAN_BASE:
        task_run_clean_offer = PythonOperator(
            task_id="task_run_clean_offer",
            python_callable=call_api,
            op_kwargs={
                "conn_id": "conn_etl_api_francetravail",
                "endpoint": "run-remove-old-francetravail",
                "endpoint_health": "health-api",
                "api_method": "POST"
            }
        )


# ====================================================
# Ordre des jobs
# ====================================================

# Dummy task
start_task = DummyOperator(task_id='start_task')
end_task = DummyOperator(task_id='end_task')


# Définition de l'ordre des tâches
start_task >> [task_run_ingest_villedereve, task_run_ingest_francetravail]
task_run_ingest_francetravail >> [task_run_ingest_villedereve_city, task_run_load_postgres_francetravail]
task_run_ingest_villedereve >> task_run_etl_villedereve
task_run_ingest_villedereve_city >> task_run_etl_villedereve_city_score
task_run_load_postgres_francetravail >> task_run_etl_francetravail
[task_run_etl_villedereve_city_score, task_run_etl_francetravail, task_run_etl_villedereve] >> end_etl_task
end_etl_task >> [group_CLEAN_BASE, end_task]