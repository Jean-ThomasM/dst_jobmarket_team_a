from airflow import DAG
from airflow.utils.dates import days_ago
from airflow.operators.python import PythonOperator
from airflow.hooks.base import BaseHook
from airflow.providers.amazon.aws.hooks.s3 import S3Hook
from botocore.exceptions import ClientError
from airflow.exceptions import AirflowFailException

def test_minio_connection(conn_id: str, buckets_to_test: list):
    """
    Teste la connexion à MinIO via S3Hook et échoue si un bucket est inaccessible.
    """
    print(f" Utilisation de la connexion Airflow : {conn_id}")
    
    conn = BaseHook.get_connection(conn_id)
    print(f"==> Connexion host: {conn.host}")
    print(f"==> Login (access_key): {conn.login}")

    s3_hook = S3Hook(aws_conn_id=conn_id)
    client = s3_hook.get_conn()  # boto3 client

    result = {}
    inaccessible_buckets = []

    for bucket_name in buckets_to_test:
        try:
            client.head_bucket(Bucket=bucket_name)
            result[bucket_name] = "Accessible"
            print(f"==> Bucket '{bucket_name}' accessible")
        except ClientError as e:
            error_code = e.response['Error']['Code']
            result[bucket_name] = f"Inaccessible: {error_code}"
            inaccessible_buckets.append(bucket_name)
            print(f"==> Bucket '{bucket_name}' inaccessible : {error_code}")

    # Si un ou plusieurs buckets sont inaccessibles, échoue la tâche
    if inaccessible_buckets:
        raise AirflowFailException(
            f"Buckets inaccessibles : {', '.join(inaccessible_buckets)}"
        )

    return result


with DAG(
    dag_id="test_minio",
    description="DAG pour tester une connexion MinIO via S3Hook et head_bucket",
    schedule_interval=None,
    start_date=days_ago(0),
    catchup=False,
    tags=["jobforgeek", "jobforgeek-minio"],
) as dag:

    task_test_minio = PythonOperator(
        task_id="task_test_minio",
        python_callable=test_minio_connection,
        op_args=[
            "conn_datalake_minio",
            ["raw-francetravail", "raw-villedereve", "done-francetravail", "logs-francetravail"],
            #["raw-francetravail", "raw-villedereve", "nimportequoi"], # pour tester si un bucket est innacessible
        ],
    )

task_test_minio