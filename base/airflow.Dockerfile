FROM apache/airflow:3.1.8-python3.11
# Keep Airflow and its Celery/Redis providers on the exact release constraints.
RUN pip install --no-cache-dir "apache-airflow[celery,redis]==3.1.8" \
    --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-3.1.8/constraints-3.11.txt"
RUN pip install --no-cache-dir "apache-airflow==3.1.8" "confluent-kafka==2.6.1"
RUN mkdir -p /opt/airflow/auth
COPY --chown=airflow:root base/init_auth.py /opt/airflow/init_auth.py

