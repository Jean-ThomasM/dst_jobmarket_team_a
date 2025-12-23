FROM apache/airflow:2.11.0

# Copie des dépendances
RUN pip install --upgrade pip

RUN pip install --no-cache-dir \
"apache-airflow" \
"apache-airflow-providers-amazon" \
"apache-airflow-providers-http" \
"apache-airflow-providers-common-compat" \
"apache-airflow-providers-standard"

# Copie des plugins
COPY plugins /opt/airflow

# Execution Entrypoint
COPY entrypoint.sh /entrypoint.sh

# bascule sur l'utilisateur airflow pour executer le entrypoint.sh
USER airflow

ENTRYPOINT ["/entrypoint.sh"]
